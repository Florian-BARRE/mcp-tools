# ====== Code Summary ======
# MessageFolderIndex: finds which files of a message folder (`<drop_root>/<task>/<folder>/`)
# already hold a given content, whatever their names (SHA-256 within
# the folder). The folder is reached through common's confinement (each folder opened from its
# parent without following a link, on the root's mount, checked in place) and listed without
# following links; only regular files of a wanted size are read, again through the drop area
# (one link, same mount), each hash bounded by the file limit. The work is bounded: at most
# MAX_LISTED_ENTRIES entries looked at and MAX_HASHED_FILES files read per call; when a bound
# leaves candidates unread, the result says the search is partial (deduplication is best-effort).

# ====== Standard Library Imports ======
from __future__ import annotations

import hashlib
import os
import stat
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import (
    AnchoredDirectory,
    CommonCategory,
    MountIdReader,
    Refusal,
    RelativePath,
    TaskDropArea,
    TaskId,
)

# ====== Local Project Imports ======
from .folder_contents import FolderContents

# ====== Constants ======
MAX_LISTED_ENTRIES: Final[int] = 500
MAX_HASHED_FILES: Final[int] = 50
_HASH_CHUNK: Final[int] = 1024 * 1024
# An entry that cannot be read as one plain file of the folder: it holds no content to match.
_UNREADABLE: Final[frozenset[CommonCategory]] = frozenset(
    {
        CommonCategory.BAD_PATH,
        CommonCategory.NOT_FOUND,
        CommonCategory.NOT_A_FILE,
        CommonCategory.LINKED_FILE,
    }
)


class MessageFolderIndex(LoggerClass):
    """The contents already saved in a task's message folders.

    Args:
        drop_area (TaskDropArea): The drop folders (every file is read through it).
        drop_root (Path): The drop root (the same as the drop area's).
        max_file_bytes (int): A file larger than this is never read.
        mounts (MountIdReader | None): Reads mount ids (a double in tests).
    """

    _drop_area: TaskDropArea
    _drop_root: Path
    _max_file_bytes: int
    _mounts: MountIdReader

    def __init__(
        self,
        drop_area: TaskDropArea,
        drop_root: Path,
        max_file_bytes: int,
        mounts: MountIdReader | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._drop_area = drop_area
        self._drop_root = drop_root
        self._max_file_bytes = max_file_bytes
        self._mounts = mounts or MountIdReader()

    # =======================
    #   Private Methods
    # =======================
    def _listed(self, task: str, folder: str, sizes: set[int]) -> tuple[list[str], bool]:
        """The names of the folder's regular files whose size is wanted (bounded listing), and
        whether the listing saw every entry."""
        task_id = TaskId.parse(task)
        relative = RelativePath.parse(folder)
        with AnchoredDirectory.open_root(self._drop_root, self._mounts) as root:
            directory = root.open_folder((task_id.value, *relative.parts), create=False)
            if directory is None:
                return [], True
            with directory:
                listed = self._scan(directory.fd, sizes)
                directory.ensure_in_place()
        return listed

    def _scan(self, fd: int, sizes: set[int]) -> tuple[list[str], bool]:
        """Look at the first MAX_LISTED_ENTRIES entries of the open folder, links not followed."""
        names: list[str] = []
        complete = True
        try:
            with os.scandir(fd) as entries:
                for seen, entry in enumerate(entries):
                    if seen >= MAX_LISTED_ENTRIES:
                        self.logger.warning("message folder index: listing bound reached")
                        complete = False
                        break
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_size in sizes:
                        names.append(entry.name)
        except OSError:
            self.logger.error("message folder index: listing failed")
            raise Refusal(CommonCategory.DISK_ERROR) from None
        return sorted(names), complete

    def _digest_at(self, task: str, path: str) -> str | None:
        """The digest of the plain file at `path`, None when it is not one (or too large)."""
        try:
            with self._drop_area.open_existing(task, path) as handle:
                return None if handle is None else self.digest_of(handle, self._max_file_bytes)
        except Refusal as refusal:
            if refusal.category in _UNREADABLE:
                return None
            raise

    # =======================
    #   Public Methods
    # =======================
    @staticmethod
    def digest_of(handle: BinaryIO, max_bytes: int) -> str | None:
        """The SHA-256 of an open file, None once it passes `max_bytes` (never read further)."""
        hasher = hashlib.sha256()
        read = 0
        while chunk := handle.read(_HASH_CHUNK):
            read += len(chunk)
            if read > max_bytes:
                return None
            hasher.update(chunk)
        return hasher.hexdigest()

    def find(self, task: str, folder: str, sizes: Iterable[int]) -> FolderContents:
        """Where each content of the given sizes already is in `<task>/<folder>/`.

        Args:
            task (str): The client's task id.
            folder (str): The message folder, relative to the task folder.
            sizes (Iterable[int]): The sizes of the contents looked for (other files are not read).

        Returns:
            FolderContents: SHA-256 -> path relative to the task folder (the first name in
            order), and `complete` False when a bound left candidate files unread.

        Raises:
            Refusal: BAD_TASK, BAD_PATH (a link or a mount on the way, a moved folder),
                DISK_ERROR.
        """
        wanted = {size for size in sizes if size <= self._max_file_bytes}
        if not wanted:
            return FolderContents()
        found: dict[str, str] = {}
        names, listed_all = self._listed(task, folder, wanted)
        complete = listed_all and len(names) <= MAX_HASHED_FILES
        for name in names[:MAX_HASHED_FILES]:
            path = f"{folder}/{name}"
            try:
                RelativePath.parse(path)
            except Refusal:
                continue  # a hidden or oddly named entry: never one of ours
            digest = self._digest_at(task, path)
            if digest is not None:
                found.setdefault(digest, path)
        self.logger.debug(
            f"message folder index (listed={len(names)}, matched={len(found)}, complete={complete})"
        )
        return FolderContents(found, complete)
