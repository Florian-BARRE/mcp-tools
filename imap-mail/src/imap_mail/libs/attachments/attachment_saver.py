# ====== Code Summary ======
# AttachmentSaver: writes attachments into a task's drop folder, one sub-folder per message:
# `<drop_root>/<task>/<date> - <subject> - uid<uid>/<file>`, through common's TaskDropArea. A
# content already in the message folder, whatever its name, is reported as already saved (found
# by MessageFolderIndex), best-effort: when its bounded search is partial, the file is saved and
# its outcome says `dedup: partial` (a second copy under a free name overwrites nothing). It
# never overwrites: a name holding another content (or anything else) makes it try the next free
# name, a bounded number of times.

# ====== Standard Library Imports ======
from __future__ import annotations

import hashlib
import os
from datetime import datetime
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import CommonCategory, Refusal, TaskDropArea

# ====== Local Project Imports ======
from .attachment_category import AttachmentCategory
from .attachment_part import AttachmentPart
from .file_namer import FileNamer
from .folder_contents import FolderContents
from .message_folder_index import MessageFolderIndex
from .save_status import SaveStatus
from .saved_file import SavedFile

# ====== Constants ======
MAX_NAME_TRIES: Final[int] = 50
# Another entry already holds the name: try the next one.
_NAME_TAKEN: Final[frozenset[CommonCategory]] = frozenset(
    {CommonCategory.ALREADY_EXISTS, CommonCategory.NOT_A_FILE, CommonCategory.LINKED_FILE}
)


class AttachmentSaver(LoggerClass):
    """Save attachments into the tasks' drop folders.

    Args:
        drop_area (TaskDropArea): The drop folders.
        index (MessageFolderIndex): Finds the contents already in a message folder.
        namer (FileNamer): The naming rules.
        max_file_bytes (int): Attachments larger than this are reported, not written.
    """

    _drop_area: TaskDropArea
    _index: MessageFolderIndex
    _namer: FileNamer
    _max_file_bytes: int

    def __init__(
        self,
        drop_area: TaskDropArea,
        index: MessageFolderIndex,
        namer: FileNamer,
        max_file_bytes: int,
    ) -> None:
        LoggerClass.__init__(self)
        self._drop_area = drop_area
        self._index = index
        self._namer = namer
        self._max_file_bytes = max_file_bytes

    # =======================
    #   Private Methods
    # =======================
    def _holds(self, task: str, path: str, digest: str, size: int) -> bool | None:
        """True when `path` holds this content, False when another, None when the name is free."""
        try:
            with self._drop_area.open_existing(task, path) as handle:
                if handle is None:
                    return None
                if os.fstat(handle.fileno()).st_size != size:
                    return False
                return self._index.digest_of(handle, self._max_file_bytes) == digest
        except Refusal as refusal:
            if refusal.category in _NAME_TAKEN:
                return False
            raise

    def _save_one(
        self, task: str, folder: str, part: AttachmentPart, present: FolderContents
    ) -> SavedFile:
        """Write one attachment, unless it is too large or its content already there."""
        digest = hashlib.sha256(part.payload).hexdigest()
        if part.size > self._max_file_bytes:
            return SavedFile(part, digest, SaveStatus.TOO_LARGE)
        if digest in present.paths:
            path = present.paths[digest]
            local = self._drop_area.folder_path(task) / path
            return SavedFile(part, digest, SaveStatus.ALREADY_SAVED, local, path)
        name = self._namer.file_name(part.filename)
        for candidate in self._namer.candidates(name, MAX_NAME_TRIES):
            path = f"{folder}/{candidate}"
            held = self._holds(task, path, digest, part.size)
            if held:
                local = self._drop_area.folder_path(task) / path
                return SavedFile(part, digest, SaveStatus.ALREADY_SAVED, local, path)
            if held is False:
                continue
            try:
                written = self._drop_area.write_new(task, path, [part.payload])
            except Refusal as refusal:
                if refusal.category is CommonCategory.ALREADY_EXISTS:
                    continue  # taken between the check and the write
                raise
            present.paths[digest] = written.relative_path
            return SavedFile(
                part,
                digest,
                SaveStatus.SAVED,
                written.local_path,
                written.relative_path,
                dedup_complete=present.complete,
            )
        raise Refusal(AttachmentCategory.NO_FREE_NAME)

    # =======================
    #   Public Methods
    # =======================
    def message_folder(self, date: datetime | None, subject: str | None, uid: str) -> str:
        """The folder of one message's attachments, under the task's drop folder."""
        return self._namer.message_folder(date, subject, uid)

    def save(
        self,
        task: str,
        folder: str,
        parts: list[AttachmentPart],
    ) -> list[SavedFile]:
        """Write `parts` into `<drop_root>/<task>/<folder>/`.

        Args:
            task (str): The client's task id (checked by the drop area).
            folder (str): The message's folder name (from `message_folder`).
            parts (list[AttachmentPart]): The attachments to write.

        Returns:
            list[SavedFile]: One outcome per attachment, in order.

        Raises:
            Refusal: NO_FREE_NAME, or a CommonCategory of the drop area (BAD_TASK, BAD_PATH,
                DISK_ERROR...).
        """
        self.logger.info(f"START save (files={len(parts)})")
        present = self._index.find(task, folder, (part.size for part in parts))
        outcomes = [self._save_one(task, folder, part, present) for part in parts]
        written = sum(outcome.status is SaveStatus.SAVED for outcome in outcomes)
        self.logger.info(f"END save (files={len(parts)}, written={written})")
        return outcomes
