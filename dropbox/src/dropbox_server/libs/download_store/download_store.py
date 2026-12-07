# ====== Code Summary ======
# DownloadStore: puts downloaded Dropbox files into the task's drop folder through the shared
# TaskDropArea (`<drop_root>/<task>/<dest>`: anchored walk, unnamed inode linked at the end, never
# over an entry). It adds what is Dropbox's own: the size limit checked before anything is
# downloaded, the body checked against the size and content hash Dropbox announced while it
# streams (a mismatch leaves nothing behind), and a name already taken recognised as the same
# file (already_saved) or refused (already_exists).

# ====== Standard Library Imports ======
from __future__ import annotations

import os
from collections.abc import Iterable, Iterator

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import CommonCategory, Refusal, RelativePath, TaskDropArea, TaskId, WrittenFile

# ====== Local Project Imports ======
from ..content_hash import ContentHasher
from ..public_models import DropboxCategory, Entry
from .saved_file import SavedFile, SaveStatus

# What open_existing may find at a taken name that is not a plain file of ours to compare: never
# overwritten, reported as a name already taken.
_TAKEN_BY_OTHER = (CommonCategory.NOT_A_FILE, CommonCategory.LINKED_FILE)


class DownloadStore(LoggerClass):
    """The downloads of every task.

    Args:
        drop_area (TaskDropArea): The task folders written into (bounded by the same limit).
        max_file_bytes (int): The largest file downloaded.
    """

    _drop_area: TaskDropArea
    _max_file_bytes: int

    def __init__(self, drop_area: TaskDropArea, max_file_bytes: int) -> None:
        LoggerClass.__init__(self)
        self._drop_area = drop_area
        self._max_file_bytes = max_file_bytes

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _checked(chunks: Iterable[bytes], source: Entry) -> Iterator[bytes]:
        """`chunks`, refused as soon as they pass the announced size, or at the end when the size
        or the content hash differ (the drop area then names nothing)."""
        expected = source.size or 0
        hasher = ContentHasher()
        received = 0
        for chunk in chunks:
            received += len(chunk)
            if received > expected:
                raise Refusal(DropboxCategory.CHANGED_DURING_DOWNLOAD)
            hasher.update(chunk)
            yield chunk
        if received != expected or hasher.hexdigest() != source.content_hash:
            raise Refusal(DropboxCategory.CHANGED_DURING_DOWNLOAD)

    # =======================
    #   Public Methods
    # =======================
    def destination(self, task: str, dest: str, source: Entry) -> str:
        """The checked path of `source` under the task's folder: `dest`, or the file's own name.

        Args:
            task (str): The client's task id.
            dest (str): The wanted path under the task folder ('' for the file's name).
            source (Entry): The Dropbox file.

        Returns:
            str: The relative path.

        Raises:
            Refusal: BAD_TASK, BAD_PATH, or TOO_LARGE before anything is downloaded.
        """
        TaskId.parse(task)
        relative = RelativePath.parse(dest or source.name)
        if (source.size or 0) > self._max_file_bytes:
            raise Refusal(CommonCategory.TOO_LARGE)
        return str(relative)

    def existing(self, task: str, dest: str, source: Entry) -> SavedFile | None:
        """The same file already at `dest`; None when the name is free.

        Raises:
            Refusal: ALREADY_EXISTS (a different file, a folder, a link), BAD_TASK, BAD_PATH,
                DISK_ERROR.
        """
        try:
            with self._drop_area.open_existing(task, dest) as handle:
                if handle is None:
                    return None
                size = os.fstat(handle.fileno()).st_size
                same = size == source.size and (
                    ContentHasher.of_exactly(handle, size) == source.content_hash
                )
        except Refusal as refusal:
            if refusal.category in _TAKEN_BY_OTHER:
                raise Refusal(CommonCategory.ALREADY_EXISTS) from None
            raise
        except OSError:
            self.logger.error("an existing file of a task folder could not be read")
            raise Refusal(CommonCategory.DISK_ERROR) from None
        if not same:
            raise Refusal(CommonCategory.ALREADY_EXISTS)
        local = WrittenFile(self._drop_area.folder_path(task) / dest, dest, size)
        return SavedFile(SaveStatus.ALREADY_SAVED, local, source)

    def save(self, task: str, dest: str, source: Entry, chunks: Iterable[bytes]) -> SavedFile:
        """Write `chunks` to `dest`, checked against `source`'s size and content hash.

        Raises:
            Refusal: ALREADY_EXISTS (the name was taken meanwhile by a different file), TOO_LARGE,
                CHANGED_DURING_DOWNLOAD, BAD_PATH, DISK_ERROR.
        """
        self.logger.info(f"START save (size={source.size})")
        try:
            written = self._drop_area.write_new(task, dest, self._checked(chunks, source))
        except Refusal as refusal:
            if refusal.category is not CommonCategory.ALREADY_EXISTS:
                raise
            same = self.existing(task, dest, source)
            if same is None:  # taken, then freed again: still nothing of ours there
                raise Refusal(CommonCategory.ALREADY_EXISTS) from None
            self.logger.info("END save (status=already_saved)")
            return same
        self.logger.info("END save (status=saved)")
        return SavedFile(SaveStatus.SAVED, written, source)
