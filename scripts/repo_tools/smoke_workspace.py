# ====== Code Summary ======
# SmokeWorkspace: the host folders of an image smoke test, laid out as docs/guides/docker.md tells
# an operator to: the drop root owned by the server's uid and the clients' group (setgid 2750: only
# the server writes, the clients read), the outbox root owned by the clients (setgid 2770: the
# server's group reads it and the purge may remove), the key file owned by the server's uid, mode
# 0400 (the clients' group cannot read it). A stale task is laid in the outbox, or in the drop root
# for a server without outbox, for the purge to remove. Ownership is set, and the folders removed at
# the end, by one-shot root containers of the image under test on the exact paths of this workspace
# only.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .command_runner import CommandRunner
from .smoke_calls import STALE_TASK, SmokeCalls

# ====== Constants ======
MARKER_NAME: Final[str] = ".mcp-task-root"
CONTAINER_WORK: Final[str] = "/work"
OLD_SECONDS: Final[int] = 10 * 86_400
_DIR_FLAGS: Final[int] = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_MAX_READ: Final[int] = 1_048_576


class SmokeWorkspace:
    """The task roots and the key file of one smoke test, under `work`.

    Args:
        work (Path): An empty temporary folder of the host user.
        runner (CommandRunner): Runs docker.
        image (str): The image under test (its chown, chmod and rm run as root).
        uid (int): The server's uid.
        gid (int): The clients' gid (the host user's group in a test).
        stale_in_drop (bool): Lay the stale task in the drop root (a server without outbox).
    """

    def __init__(
        self,
        work: Path,
        runner: CommandRunner,
        image: str,
        uid: int,
        gid: int,
        stale_in_drop: bool = False,
    ) -> None:
        self.work = work
        self.drop = work / "drop"
        self.outbox = work / "outbox"
        self.key_file = work / "mcp_token"
        self.stale_root = self.drop if stale_in_drop else self.outbox
        self._runner = runner
        self._image = image
        self._uid = uid
        self._gid = gid

    # =======================
    #   Private Methods
    # =======================
    def _as_root(self, command: str, *arguments: str) -> bool:
        """Run `command arguments` as root in the image, with the workspace at /work."""
        return self._runner.run(
            [
                "docker", "run", "--rm", "--user", "0:0", "--network", "none",
                "-v", f"{self.work}:{CONTAINER_WORK}", "--entrypoint", command,
                self._image, *arguments,
            ],
            cwd=self.work,
        )  # fmt: skip

    @staticmethod
    def _open_inside(root: Path, relative: str, create: bool) -> int:
        """Open `root/relative` from the root's descriptor, never following a link.

        With `create`, makes the missing folders (group-writable) and a new file (never over an
        entry); else opens an existing regular file for reading. The caller closes the result.
        """
        *folders, name = SmokeCalls.check_path(relative).split("/")
        fd = os.open(root, _DIR_FLAGS)
        try:
            for folder in folders:
                made = False
                if create:
                    try:
                        os.mkdir(folder, 0o2775, dir_fd=fd)
                        made = True
                    except FileExistsError:
                        pass
                child = os.open(folder, _DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
                if made:
                    os.fchmod(fd, 0o2775)  # mkdir applies the umask
            flags = os.O_NOFOLLOW | os.O_CLOEXEC
            flags |= os.O_WRONLY | os.O_CREAT | os.O_EXCL if create else os.O_RDONLY | os.O_NONBLOCK
            return os.open(name, flags, 0o664, dir_fd=fd)
        finally:
            os.close(fd)

    # =======================
    #   Public Methods
    # =======================
    def prepare(self, key: str, outbox_files: dict[str, str]) -> bool:
        """Lay the folders out with their documented owners and modes."""
        for root in (self.drop, self.outbox):
            root.mkdir()
            (root / MARKER_NAME).write_text("", encoding="utf-8")
        # The clients write with umask 0002, so the server's group may remove what the purge takes.
        for relative, text in outbox_files.items():
            with os.fdopen(self._open_inside(self.outbox, relative, create=True), "wb") as handle:
                handle.write(text.encode("utf-8"))
        stale = self.stale_root / STALE_TASK / "old.txt"
        stale.parent.mkdir(mode=0o2775)
        os.chmod(stale.parent, 0o2775)
        stale.write_text("old", encoding="utf-8")
        for path in (stale, stale.parent):
            os.utime(path, (path.stat().st_mtime - OLD_SECONDS,) * 2)
        os.chmod(self.outbox, 0o2770)
        self.key_file.write_text(key, encoding="utf-8")
        owner = f"{self._uid}:{self._gid}"
        return (
            self._as_root(
                "chown", owner, f"{CONTAINER_WORK}/drop", f"{CONTAINER_WORK}/drop/{MARKER_NAME}"
            )
            and self._as_root("chmod", "2750", f"{CONTAINER_WORK}/drop")
            and self._as_root("chown", f"{self._uid}:0", f"{CONTAINER_WORK}/mcp_token")
            and self._as_root("chmod", "0400", f"{CONTAINER_WORK}/mcp_token")
        )

    def key_hidden_from_clients(self) -> bool:
        """Whether the host user (one of the clients' group) cannot read the key file."""
        if os.geteuid() == 0:
            return True  # root reads anything: nothing to learn here
        try:
            self.key_file.read_bytes()
        except PermissionError:
            return True
        return False

    def stale_task_removed(self) -> bool:
        """Whether the purge removed the stale task (and kept the marker of its root)."""
        root = self.stale_root
        return not (root / STALE_TASK).exists() and (root / MARKER_NAME).exists()

    def drop_text(self, relative: str) -> str | None:
        """The text of a regular file the server wrote, read as a client (group), or None.

        The path is checked and walked without following a link: the container writes the drop.
        """
        try:
            fd = self._open_inside(self.drop, relative, create=False)
        except OSError:
            return None
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            return None
        with os.fdopen(fd, "rb") as handle:
            data = handle.read(_MAX_READ + 1)
        if len(data) > _MAX_READ:
            return None
        return data.decode("utf-8", "replace")

    def remove(self) -> None:
        """Remove what the server's uid owns (only the exact paths of this workspace)."""
        self._as_root(
            "rm",
            "-rf",
            "--one-file-system",
            f"{CONTAINER_WORK}/drop",
            f"{CONTAINER_WORK}/mcp_token",
        )
