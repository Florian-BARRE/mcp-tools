# ====== Code Summary ======
# TaskDropArea: where a server writes the files of a task, `<drop_root>/<task>/<relative path>`. A
# file is written into an unnamed inode of its folder (O_TMPFILE), bounded in size, then linked to
# its name, which fails if the name is taken: no temporary name exists, nothing is overwritten. The
# folder is then checked in place: if it moved out of the root meanwhile, the file just linked is
# taken back (by inode, only our own) and the call refused. Every descriptor is closed on every
# path.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal
from .anchored_directory import AnchoredDirectory
from .mount_id_reader import MountIdReader
from .relative_path import RelativePath
from .task_id import TaskId
from .written_file import WrittenFile


class TaskDropArea(LoggerClass):
    """The task folders a server writes into.

    Args:
        root (Path): The drop root (set by the operator, writable by this process).
        max_file_bytes (int): The largest file written.
        mounts (MountIdReader | None): Reads mount ids (a double in tests).
    """

    _root: Path
    _max_file_bytes: int
    _mounts: MountIdReader

    def __init__(
        self, root: Path, max_file_bytes: int, mounts: MountIdReader | None = None
    ) -> None:
        LoggerClass.__init__(self)
        self._root = root
        self._max_file_bytes = max_file_bytes
        self._mounts = mounts or MountIdReader()

    # =======================
    #   Private Methods
    # =======================
    def _write_all(self, fd: int, chunks: Iterable[bytes]) -> int:
        """Stream `chunks` into `fd`; refuse once the size passes the limit. Returns the size."""
        written = 0
        for chunk in chunks:
            written += len(chunk)
            if written > self._max_file_bytes:
                raise Refusal(CommonCategory.TOO_LARGE)
            view = memoryview(chunk)
            try:
                while view:
                    view = view[os.write(fd, view) :]
            except OSError:
                self.logger.error("write failed in a task folder")
                raise Refusal(CommonCategory.DISK_ERROR) from None
        return written

    # =======================
    #   Public Methods
    # =======================
    def folder_path(self, task: str) -> Path:
        """The local folder of `task` (it may not exist yet).

        Raises:
            Refusal: BAD_TASK.
        """
        return self._root / TaskId.parse(task).value

    def write_new(self, task: str, path: str, chunks: Iterable[bytes]) -> WrittenFile:
        """Write a new file into the task's folder, making its folders; never over an entry.

        The chunks are consumed entirely before the file gets its name: a chunk iterator that raises
        (a content check that fails at the end, for example) leaves nothing behind.

        Args:
            task (str): The client's task id.
            path (str): The file's path under the task folder.
            chunks (Iterable[bytes]): The content.

        Returns:
            WrittenFile: The written file.

        Raises:
            Refusal: BAD_TASK, BAD_PATH, TOO_LARGE, ALREADY_EXISTS, DISK_ERROR, or what
                `chunks` raises.
        """
        task_id = TaskId.parse(task)
        relative = RelativePath.parse(path)
        self.logger.info(f"START write_new (task={task_id.value}, depth={len(relative.parts)})")
        with AnchoredDirectory.open_root(self._root, self._mounts) as root:
            folder = root.open_folder((task_id.value, *relative.folders), create=True)
            if folder is None:  # create=True makes every folder or refuses: never None here
                raise Refusal(CommonCategory.DISK_ERROR)
            with folder:
                fd = folder.new_anonymous_file()
                try:
                    size = self._write_all(fd, chunks)
                    folder.link_anonymous(fd, relative.name)
                    try:
                        folder.ensure_in_place()
                    except Refusal:
                        folder.unlink_own(relative.name, fd)
                        raise
                finally:
                    # Closing an unnamed inode that was never linked frees it: nothing to remove.
                    os.close(fd)
        self.logger.info(f"END write_new (task={task_id.value}, size={size})")
        return WrittenFile(self._root / task_id.value / str(relative), str(relative), size)

    @contextmanager
    def open_existing(self, task: str, path: str) -> Iterator[BinaryIO | None]:
        """Open the file already at `path` in the task's folder, to compare it with a new one.

        Args:
            task (str): The client's task id.
            path (str): The file's path under the task folder.

        Yields:
            BinaryIO | None: The open regular file, or None when nothing has this name.

        Raises:
            Refusal: BAD_TASK, BAD_PATH (a link or a mount on the way, a moved folder),
                NOT_A_FILE (a folder, a link, a FIFO has the name), LINKED_FILE, DISK_ERROR.
        """
        task_id = TaskId.parse(task)
        relative = RelativePath.parse(path)
        with AnchoredDirectory.open_root(self._root, self._mounts) as root:
            folder = root.open_folder((task_id.value, *relative.folders), create=False)
            if folder is None:
                yield None
                return
            with folder:
                try:
                    fd = folder.open_regular_file(relative.name)
                except Refusal as refusal:
                    if refusal.category is CommonCategory.NOT_FOUND:
                        yield None
                        return
                    if refusal.category is CommonCategory.BAD_PATH:
                        raise Refusal(CommonCategory.NOT_A_FILE) from None
                    raise
                with os.fdopen(fd, "rb") as handle:
                    folder.ensure_in_place()
                    yield handle
