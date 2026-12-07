# ====== Code Summary ======
# TaskTreeRemover: removes one task folder exactly as its TreeSnapshot recorded it, and nothing
# else. Each folder is opened from its parent's descriptor (O_NOFOLLOW) and must keep its inode, its
# mount, its modification time, its path and its list of names; each entry must keep its inode and
# its modification time right before it is unlinked; folders are removed with rmdir, which only
# removes an empty one. Anything else (a file written meanwhile, a folder moved in or out, a mount)
# stops the removal with TreeChangedError: what changed is left in place.
#
# Every removal is an unlink or rmdir of one name relative to a folder descriptor opened with
# O_NOFOLLOW from its parent's descriptor, down from the root's: nothing is removed by a full path.
# Cost: each scanned folder is listed once more (stopping past its scanned count) and each scanned
# entry checked once, so a removal visits at most the entries its scan counted; TaskPurger reserves
# that count from the run's budget before calling it.
#
# Boundary and residual risk (docs/decisions.md, "Confinement of the task files"): the boundary is
# the deployment, where the purge container sees only the drop and outbox mounts, so nothing outside
# them can be reached whatever is renamed. The checks above are not atomic with the unlink: a client
# writing in the outbox during the purge can swap an entry between its last check and its unlink,
# and the wrong entry of that task folder then loses its name (data with another link stays). This
# is accepted: the purge is not atomic against concurrent writers.

# ====== Standard Library Imports ======
from __future__ import annotations

import os

# ====== Local Project Imports ======
from ..task_area import MountIdReader
from .task_tree_scanner import DIR_FLAGS
from .tree_snapshot import TreeChangedError, TreeSnapshot


class TaskTreeRemover:
    """Remove scanned task folders of one root.

    Args:
        mounts (MountIdReader): Reads mount ids.
        mount_id (int): The root's mount id.
        root_path (str): The root's real path (the kernel's view of the root descriptor).
    """

    _mounts: MountIdReader
    _mount_id: int
    _root_path: str

    def __init__(self, mounts: MountIdReader, mount_id: int, root_path: str) -> None:
        self._mounts = mounts
        self._mount_id = mount_id
        self._root_path = root_path

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _in_place(fd: int, path: str) -> None:
        """Stop when the folder `fd` no longer sits at `path`."""
        if os.readlink(f"/proc/self/fd/{fd}") != path:
            raise TreeChangedError

    def _open_checked(self, parent_fd: int, name: str, snapshot: TreeSnapshot, path: str) -> int:
        """Open the folder `name` and check it against its snapshot; returns its descriptor."""
        try:
            fd = os.open(name, DIR_FLAGS, dir_fd=parent_fd)
        except OSError:
            raise TreeChangedError from None
        try:
            info = os.fstat(fd)
            if (
                info.st_ino != snapshot.ino
                or info.st_mtime_ns != snapshot.mtime_ns
                or self._mounts.of(fd) != self._mount_id
            ):
                raise TreeChangedError
            self._in_place(fd, path)
            with os.scandir(fd) as entries:
                limit = len(snapshot.names())
                names = set()
                for entry in entries:
                    names.add(entry.name)
                    if len(names) > limit:
                        raise TreeChangedError
            if names != snapshot.names():
                raise TreeChangedError
        except BaseException:
            os.close(fd)
            raise
        return fd

    def _remove(self, parent_fd: int, name: str, snapshot: TreeSnapshot, path: str) -> None:
        """Empty the folder `name` as scanned, then rmdir it (depth bounded by the scan)."""
        fd = self._open_checked(parent_fd, name, snapshot, path)
        try:
            for child, sub in snapshot.folders.items():
                self._remove(fd, child, sub, f"{path}/{child}")
            for child, stamp in snapshot.entries.items():
                self._in_place(fd, path)
                info = os.stat(child, dir_fd=fd, follow_symlinks=False)
                if info.st_ino != stamp.ino or info.st_mtime_ns != stamp.mtime_ns:
                    raise TreeChangedError
                os.unlink(child, dir_fd=fd)
        finally:
            os.close(fd)
        self._in_place(parent_fd, path.rsplit("/", 1)[0])
        if os.stat(name, dir_fd=parent_fd, follow_symlinks=False).st_ino != snapshot.ino:
            raise TreeChangedError
        os.rmdir(name, dir_fd=parent_fd)

    # =======================
    #   Public Methods
    # =======================
    def remove(self, root_fd: int, name: str, snapshot: TreeSnapshot) -> None:
        """Remove the task folder `name` of the root, as scanned.

        Raises:
            TreeChangedError: Something differs from the snapshot (what is left stays).
            OSError: A removal failed (ENOTEMPTY when an entry appeared, for example).
            Refusal: DISK_ERROR when a mount id cannot be read.
        """
        self._remove(root_fd, name, snapshot, f"{self._root_path}/{name}")
