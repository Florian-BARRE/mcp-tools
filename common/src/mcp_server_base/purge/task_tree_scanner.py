# ====== Code Summary ======
# TaskTreeScanner: walks one task folder from descriptors (O_NOFOLLOW, never a link, never another
# mount) into a TreeSnapshot, within a depth and an entry budget: a deep or huge tree stops the walk
# with TreeLimitError instead of exhausting the stack or the run.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import stat
from typing import Final

# ====== Local Project Imports ======
from ..task_area import MountIdReader
from .tree_snapshot import EntryStamp, TreeChangedError, TreeLimitError, TreeSnapshot

# ====== Constants ======
DIR_FLAGS: Final[int] = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


class TaskTreeScanner:
    """Scan task folders of one root.

    Args:
        mounts (MountIdReader): Reads mount ids.
        mount_id (int): The root's mount id; a folder on another one stops the walk.
        max_depth (int): The deepest folder level walked under a task folder.
    """

    _mounts: MountIdReader
    _mount_id: int
    _max_depth: int
    _budget: int
    _allowed: int

    def __init__(self, mounts: MountIdReader, mount_id: int, max_depth: int) -> None:
        self._mounts = mounts
        self._mount_id = mount_id
        self._max_depth = max_depth
        self._budget = 0
        self._allowed = 0

    # =======================
    #   Private Methods
    # =======================
    def _folder(self, parent_fd: int, name: str, depth: int) -> TreeSnapshot:
        """Snapshot the folder `name` of `parent_fd` (recursion bounded by `max_depth`)."""
        if depth > self._max_depth:
            raise TreeLimitError
        fd = os.open(name, DIR_FLAGS, dir_fd=parent_fd)
        try:
            if self._mounts.of(fd) != self._mount_id:
                raise TreeChangedError
            info = os.fstat(fd)
            snapshot = TreeSnapshot(info.st_ino, info.st_mtime_ns, newest_ns=info.st_mtime_ns)
            with os.scandir(fd) as entries:
                listed = []
                for entry in entries:
                    self._budget -= 1
                    if self._budget < 0:
                        raise TreeLimitError
                    listed.append(entry.name)
            for child in listed:
                item = os.stat(child, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISDIR(item.st_mode):
                    sub = self._folder(fd, child, depth + 1)
                    snapshot.folders[child] = sub
                    snapshot.newest_ns = max(snapshot.newest_ns, sub.newest_ns)
                else:
                    snapshot.entries[child] = EntryStamp(item.st_ino, item.st_mtime_ns)
                    snapshot.newest_ns = max(snapshot.newest_ns, item.st_mtime_ns)
            return snapshot
        finally:
            os.close(fd)

    # =======================
    #   Public Methods
    # =======================
    def scan(self, root_fd: int, name: str, max_entries: int) -> tuple[TreeSnapshot, int]:
        """Snapshot the task folder `name` of the root.

        Args:
            root_fd (int): The root's descriptor.
            name (str): A task folder name.
            max_entries (int): The most entries walked.

        Returns:
            tuple[TreeSnapshot, int]: The snapshot and the number of entries walked (`walked`
            gives it after a failed scan too).

        Raises:
            TreeLimitError: Too many entries or too deep.
            TreeChangedError: A folder on another mount.
            OSError: A folder cannot be read (or changed type while walked).
            Refusal: DISK_ERROR when a mount id cannot be read.
        """
        self._budget = self._allowed = max_entries
        snapshot = self._folder(root_fd, name, 0)
        return snapshot, self.walked

    @property
    def walked(self) -> int:
        """The entries walked by the last scan, finished or not (at most its `max_entries`)."""
        return min(self._allowed, self._allowed - self._budget)
