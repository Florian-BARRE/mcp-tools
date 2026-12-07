# ====== Code Summary ======
# TrackedFiles: the files of the repository as git tracks them (added files included), read once,
# for the structure guards.

# ====== Standard Library Imports ======
from __future__ import annotations

import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class TrackedFiles:
    """The repository's tracked files, relative to its root."""

    @staticmethod
    @cache
    def all() -> tuple[str, ...]:
        """Every tracked (or added) file that still exists, '/' separated."""
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout.splitlines()
        return tuple(sorted(path for path in listed if (ROOT / path).is_file()))

    @staticmethod
    def matching(suffix: str) -> list[str]:
        """The tracked files whose name ends with `suffix`."""
        return [path for path in TrackedFiles.all() if path.endswith(suffix)]

    @staticmethod
    def read(path: str) -> str:
        """The text of a tracked file."""
        return (ROOT / path).read_text(encoding="utf-8")
