# ====== Code Summary ======
# AnchoredDirectory: a folder held by a descriptor, inside one task root. Its confinement rules:
#   - every child folder is opened from its parent's descriptor with O_NOFOLLOW (a link is refused);
#   - every folder and file must be on the root's own mount (no mount or bind mount under a root);
#   - a file is read only when it is regular with exactly one link (no hard link to elsewhere);
#   - `ensure_in_place` checks that the folder still sits at the path it was opened at, so a folder
#     moved out of the root while a call ran is detected before the call answers.
# Every descriptor is closed on every path, failures included. An OSError becomes a public refusal;
# the log gets its errno name only, never a path. The only removal (`unlink_own`) is an unlink of
# one name relative to the folder's descriptor. These checks are not atomic with the read or the
# unlink: the confinement boundary is the deployment (only the drop and outbox roots are mounted),
# and an entry swapped by a writer of the same root stays inside it (docs/decisions.md,
# "Confinement of the task files").

# ====== Standard Library Imports ======
from __future__ import annotations

import errno
import os
import stat
from pathlib import Path
from types import TracebackType
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal
from .mount_id_reader import MountIdReader

# ====== Constants ======
# Asked at mkdir only, never set afterwards: a setgid root passes its group on to every sub-folder,
# which may read but not change what the server writes (only the server writes in a drop root).
FOLDER_MODE: Final[int] = 0o755
FILE_MODE: Final[int] = 0o644
_ROOT_FLAGS: Final[int] = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
_DIR_FLAGS: Final[int] = _ROOT_FLAGS | os.O_NOFOLLOW
# O_NONBLOCK: a FIFO put in a task folder must not hang the server; regular files ignore it.
_READ_FLAGS: Final[int] = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
_LINK_ERRORS: Final[frozenset[int]] = frozenset({errno.ELOOP, errno.ENOTDIR})


class AnchoredDirectory(LoggerClass):
    """One open folder of a task root; close it (or use it as a context manager) when done.

    Args:
        fd (int): An open descriptor of the folder, now owned by this object.
        path (str): The path the folder was opened at (the kernel's view of the root, then names).
        mount_id (int): The root's mount id, which every folder and file must share.
        mounts (MountIdReader): Reads mount ids.
    """

    fd: int
    path: str
    _mount_id: int
    _mounts: MountIdReader

    def __init__(self, fd: int, path: str, mount_id: int, mounts: MountIdReader) -> None:
        LoggerClass.__init__(self)
        self.fd = fd
        self.path = path
        self._mount_id = mount_id
        self._mounts = mounts

    # =======================
    #   Private Methods
    # =======================
    def _refusal(self, err: OSError) -> Refusal:
        """The public reason of a failed filesystem call (logged by errno name only)."""
        if err.errno in _LINK_ERRORS:
            return Refusal(CommonCategory.BAD_PATH)
        if err.errno == errno.ENOENT:
            return Refusal(CommonCategory.NOT_FOUND)
        if err.errno == errno.EISDIR:
            return Refusal(CommonCategory.NOT_A_FILE)
        self.logger.error(f"filesystem call failed (errno={errno.errorcode.get(err.errno, '?')})")
        return Refusal(CommonCategory.DISK_ERROR)

    def _check_mount(self, fd: int) -> None:
        """Refuse a descriptor on another mount than the root's (closing it)."""
        try:
            same = self._mounts.of(fd) == self._mount_id
        except Refusal:
            os.close(fd)
            raise
        if not same:
            os.close(fd)
            self.logger.warning("a mount under a task root was refused")
            raise Refusal(CommonCategory.BAD_PATH)

    def _open_child(self, name: str, create: bool) -> AnchoredDirectory | None:
        """The sub-folder `name`, made when asked; None when missing and not asked to make it."""
        # Two rounds: another call may make the same folder between our open and our mkdir.
        for _ in range(2):
            try:
                fd = os.open(name, _DIR_FLAGS, dir_fd=self.fd)
            except FileNotFoundError:
                if not create:
                    return None
                try:
                    os.mkdir(name, FOLDER_MODE, dir_fd=self.fd)
                except FileExistsError:
                    continue
                except OSError as err:
                    raise self._refusal(err) from None
                continue
            except OSError as err:
                raise self._refusal(err) from None
            self._check_mount(fd)
            return AnchoredDirectory(fd, f"{self.path}/{name}", self._mount_id, self._mounts)
        raise Refusal(CommonCategory.BAD_PATH)

    # =======================
    #   Public Methods
    # =======================
    @classmethod
    def open_root(cls, root: Path, mounts: MountIdReader) -> AnchoredDirectory:
        """Open a root folder set by the operator (trusted: it may be reached through a link).

        Raises:
            Refusal: DISK_ERROR when the root cannot be opened or its mount read.
        """
        try:
            fd = os.open(root, _ROOT_FLAGS)
        except OSError:
            raise Refusal(CommonCategory.DISK_ERROR) from None
        try:
            mount_id = mounts.of(fd)
            path = os.readlink(f"/proc/self/fd/{fd}")
        except Refusal, OSError:
            os.close(fd)
            raise Refusal(CommonCategory.DISK_ERROR) from None
        return cls(fd, path, mount_id, mounts)

    def open_folder(self, names: tuple[str, ...], create: bool) -> AnchoredDirectory | None:
        """Walk down `names`, one folder at a time, never following a link nor crossing a mount.

        Args:
            names (tuple[str, ...]): Checked folder names, outermost first (empty: this folder
                again).
            create (bool): Make the missing folders.

        Returns:
            AnchoredDirectory | None: The last folder (to close), None when one is missing and not
            made.

        Raises:
            Refusal: BAD_PATH (a link, a non-folder or a mount on the way), DISK_ERROR.
        """
        current = AnchoredDirectory(os.dup(self.fd), self.path, self._mount_id, self._mounts)
        try:
            for name in names:
                child = current._open_child(name, create)
                current.close()
                if child is None:
                    return None
                current = child
        except BaseException:
            current.close()
            raise
        return current

    def open_regular_file(self, name: str) -> int:
        """Open the entry `name` for reading: a regular file, one link, on the root's mount.

        The caller closes the returned descriptor.

        Raises:
            Refusal: NOT_FOUND, BAD_PATH (a link, another mount), NOT_A_FILE, LINKED_FILE,
                DISK_ERROR.
        """
        try:
            fd = os.open(name, _READ_FLAGS, dir_fd=self.fd)
        except OSError as err:
            raise self._refusal(err) from None
        try:
            info = os.fstat(fd)
        except OSError as err:
            os.close(fd)
            raise self._refusal(err) from None
        if not stat.S_ISREG(info.st_mode):
            os.close(fd)
            raise Refusal(CommonCategory.NOT_A_FILE)
        if info.st_nlink != 1:
            os.close(fd)
            raise Refusal(CommonCategory.LINKED_FILE)
        self._check_mount(fd)
        return fd

    def new_anonymous_file(self) -> int:
        """An unnamed file in this folder (O_TMPFILE): it disappears when closed unless linked.

        Raises:
            Refusal: DISK_ERROR.
        """
        try:
            fd = os.open(".", os.O_TMPFILE | os.O_WRONLY | os.O_CLOEXEC, FILE_MODE, dir_fd=self.fd)
        except OSError as err:
            raise self._refusal(err) from None
        try:
            os.fchmod(fd, FILE_MODE)
        except OSError as err:
            os.close(fd)
            raise self._refusal(err) from None
        return fd

    def link_anonymous(self, fd: int, name: str) -> None:
        """Give the unnamed file `fd` the name `name`; never replaces an existing entry.

        Raises:
            Refusal: ALREADY_EXISTS when the name is taken, DISK_ERROR.
        """
        try:
            os.link(f"/proc/self/fd/{fd}", name, dst_dir_fd=self.fd, follow_symlinks=True)
        except FileExistsError:
            raise Refusal(CommonCategory.ALREADY_EXISTS) from None
        except OSError as err:
            raise self._refusal(err) from None

    def unlink_own(self, name: str, fd: int) -> None:
        """Remove the name `name` only if it still names the file open as `fd` (our own file).

        Used to take back a file written into a folder that moved out of its root meanwhile.
        """
        try:
            if os.stat(name, dir_fd=self.fd, follow_symlinks=False).st_ino == os.fstat(fd).st_ino:
                os.unlink(name, dir_fd=self.fd)
        except OSError:
            self.logger.warning("a file written into a moved folder could not be taken back")

    def ensure_in_place(self) -> None:
        """Check that this folder still sits where it was opened (not moved, not removed).

        Raises:
            Refusal: BAD_PATH when it moved, DISK_ERROR when the check cannot be made.
        """
        try:
            current = os.readlink(f"/proc/self/fd/{self.fd}")
        except OSError:
            raise Refusal(CommonCategory.DISK_ERROR) from None
        if current != self.path:
            self.logger.warning("a task folder moved while a call ran: refused")
            raise Refusal(CommonCategory.BAD_PATH)

    def close(self) -> None:
        """Close the descriptor (once)."""
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    # =======================
    #   Context Manager
    # =======================
    def __enter__(self) -> AnchoredDirectory:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
