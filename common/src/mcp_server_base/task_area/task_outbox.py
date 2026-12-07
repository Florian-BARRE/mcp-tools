# ====== Code Summary ======
# TaskOutbox: where a server reads the files a client hands it (the attachments of a draft), only
# from `<outbox_root>/<task>/<relative path>`: regular files with one link, on the root's mount,
# opened from the root's descriptor without following any link, the count, each size and the total
# checked while reading; the folder is checked in place after the read (a folder moved out of the
# root during the call is refused). Every descriptor is closed on every path.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
from pathlib import Path

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal
from .anchored_directory import AnchoredDirectory
from .mount_id_reader import MountIdReader
from .outgoing_file import OutgoingFile
from .relative_path import RelativePath
from .task_id import TaskId


class TaskOutbox(LoggerClass):
    """The task folders a server reads from.

    Args:
        root (Path): The outbox root (set by the operator, readable by this process).
        max_file_bytes (int): The largest file read.
        max_total_bytes (int): The largest sum of the files of one call.
        max_files (int): The most files of one call.
        mounts (MountIdReader | None): Reads mount ids (a double in tests).
    """

    _root: Path
    _max_file_bytes: int
    _max_total_bytes: int
    _max_files: int
    _mounts: MountIdReader

    def __init__(
        self,
        root: Path,
        *,
        max_file_bytes: int,
        max_total_bytes: int,
        max_files: int,
        mounts: MountIdReader | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._root = root
        self._max_file_bytes = max_file_bytes
        self._max_total_bytes = max_total_bytes
        self._max_files = max_files
        self._mounts = mounts or MountIdReader()

    # =======================
    #   Private Methods
    # =======================
    def _read_one(
        self, root: AnchoredDirectory, task: TaskId, raw: str, budget: int
    ) -> OutgoingFile:
        """One file of the task's outbox, at most `budget` bytes."""
        relative = RelativePath.parse(raw)
        folder = root.open_folder((task.value, *relative.folders), create=False)
        if folder is None:
            raise Refusal(CommonCategory.NOT_FOUND)
        with folder:
            fd = folder.open_regular_file(relative.name)
            with os.fdopen(fd, "rb") as handle:
                limit = min(self._max_file_bytes, budget)
                try:
                    data = handle.read(limit + 1)
                except OSError:
                    self.logger.error("read failed in a task outbox")
                    raise Refusal(CommonCategory.DISK_ERROR) from None
            folder.ensure_in_place()
        if len(data) > limit:
            raise Refusal(CommonCategory.TOO_LARGE)
        return OutgoingFile(str(relative), relative.name, data)

    # =======================
    #   Public Methods
    # =======================
    def folder_path(self, task: str) -> Path:
        """The local folder where the client puts the files of `task` (it may not exist yet).

        Raises:
            Refusal: BAD_TASK.
        """
        return self._root / TaskId.parse(task).value

    def read(self, task: str, paths: list[str]) -> list[OutgoingFile]:
        """Read every asked file of the task's outbox, or refuse the whole call.

        Args:
            task (str): The client's task id.
            paths (list[str]): The files' paths under the task's outbox folder.

        Returns:
            list[OutgoingFile]: The files, in the order asked.

        Raises:
            Refusal: BAD_TASK, TOO_MANY_FILES, BAD_PATH (a link or a mount on the way, a moved
                folder), NOT_FOUND, NOT_A_FILE, LINKED_FILE, TOO_LARGE, DISK_ERROR.
        """
        task_id = TaskId.parse(task)
        if len(paths) > self._max_files:
            raise Refusal(CommonCategory.TOO_MANY_FILES)
        self.logger.info(f"START read (task={task_id.value}, files={len(paths)})")
        files: list[OutgoingFile] = []
        budget = self._max_total_bytes
        with AnchoredDirectory.open_root(self._root, self._mounts) as root:
            for raw in paths:
                item = self._read_one(root, task_id, raw, budget)
                budget -= len(item.data)
                files.append(item)
        self.logger.info(f"END read (task={task_id.value}, bytes={self._max_total_bytes - budget})")
        return files
