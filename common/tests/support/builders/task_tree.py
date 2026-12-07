# ====== Code Summary ======
# TaskTree: builds task roots and task folders on disk for a test (marker file, files, links, ages).

# ====== Standard Library Imports ======
from __future__ import annotations

import os
from pathlib import Path

# ====== Third-Party Library Imports ======
from mcp_server_base import MARKER_NAME


class TaskTree:
    """A task root under a test's temporary folder.

    Args:
        root (Path): The root to fill (made when missing).
        marked (bool): Whether to write the purge marker file.
    """

    def __init__(self, root: Path, marked: bool = True) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        if marked:
            (root / MARKER_NAME).write_text("", encoding="utf-8")

    def file(
        self, relative: str, content: bytes = b"data", age_s: float = 0.0, now: float = 0.0
    ) -> Path:
        """Write a file (and its folders); with `age_s`, date it `age_s` seconds before `now`."""
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        if age_s:
            self.age(relative, age_s, now)
        return path

    def age(self, relative: str, age_s: float, now: float) -> None:
        """Date `relative` and every folder above it inside the root at `now - age_s`."""
        stamp = now - age_s
        path = self.root / relative
        while path != self.root:
            os.utime(path, (stamp, stamp), follow_symlinks=False)
            path = path.parent
