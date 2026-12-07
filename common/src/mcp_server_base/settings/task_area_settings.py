# ====== Code Summary ======
# TaskAreaSettings: where a server writes the files of a task (`<PREFIX>DROP_ROOT`), where it reads
# the files a draft attaches (`<PREFIX>OUTBOX_ROOT`, for servers that read local files) and the size
# limits.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .settings_checker import SettingsChecker

# ====== Constants ======
MB: Final[int] = 1024 * 1024
DEFAULT_MAX_FILE_MB: Final[int] = 100
DEFAULT_MAX_TOTAL_MB: Final[int] = 100
DEFAULT_MAX_FILES: Final[int] = 10


@dataclass(frozen=True)
class TaskAreaSettings:
    """The local folders of a server and their limits.

    Attributes:
        drop_root (Path): Root of the task folders a server writes into.
        outbox_root (Path | None): Root of the task folders a server reads from;
            None when it reads none.
        max_file_bytes (int): The largest file written or read.
        max_total_bytes (int): The largest sum of the files read in one call.
        max_files (int): The most files read in one call.
    """

    drop_root: Path
    outbox_root: Path | None
    max_file_bytes: int
    max_total_bytes: int
    max_files: int

    @property
    def roots(self) -> tuple[Path, ...]:
        """Every root this server keeps task folders in (what the purge cleans)."""
        return (self.drop_root,) if self.outbox_root is None else (self.drop_root, self.outbox_root)

    @classmethod
    def read(cls, checker: SettingsChecker, prefix: str, with_outbox: bool) -> TaskAreaSettings:
        """Read the task area of the server whose variables start with `prefix`.

        Args:
            checker (SettingsChecker): The checker collecting the problems.
            prefix (str): The server's variable prefix, with its trailing underscore.
            with_outbox (bool): Whether this server reads local files (then the outbox is required).

        Returns:
            TaskAreaSettings: The settings (meaningless until `checker.raise_if_problems()` passed).
        """
        drop_root = checker.writable_dir(f"{prefix}DROP_ROOT")
        outbox_root = checker.readable_dir(f"{prefix}OUTBOX_ROOT") if with_outbox else None
        return cls(
            drop_root=drop_root,
            outbox_root=outbox_root,
            max_file_bytes=checker.positive_int(f"{prefix}MAX_FILE_MB", DEFAULT_MAX_FILE_MB) * MB,
            max_total_bytes=checker.positive_int(f"{prefix}MAX_TOTAL_MB", DEFAULT_MAX_TOTAL_MB)
            * MB,
            max_files=checker.positive_int(f"{prefix}MAX_FILES", DEFAULT_MAX_FILES),
        )
