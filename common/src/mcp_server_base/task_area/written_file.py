# ====== Code Summary ======
# WrittenFile: what a write into a task folder produced, as a tool reports it to the client.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WrittenFile:
    """One file written into a task folder.

    Attributes:
        local_path (Path): The absolute local path (the client copies the file from there).
        relative_path (str): The path under the task folder.
        size (int): Its size in bytes.
    """

    local_path: Path
    relative_path: str
    size: int

    def describe(self) -> dict[str, object]:
        """The file as a tool returns it."""
        return {
            "local_path": str(self.local_path),
            "relative_path": self.relative_path,
            "size": self.size,
        }
