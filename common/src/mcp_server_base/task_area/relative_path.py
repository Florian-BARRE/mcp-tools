# ====== Code Summary ======
# RelativePath: a file path a client gives inside its task folder, checked as text before any
# access: relative, bounded, and without an empty, '.', '..' or hidden part.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal

# ====== Constants ======
MAX_PATH_LENGTH: Final[int] = 512
MAX_DEPTH: Final[int] = 16


@dataclass(frozen=True)
class RelativePath:
    """A checked path under a task folder.

    Attributes:
        parts (tuple[str, ...]): The folder names, then the file name.
    """

    parts: tuple[str, ...]

    @property
    def name(self) -> str:
        """The file name (the last part)."""
        return self.parts[-1]

    @property
    def folders(self) -> tuple[str, ...]:
        """The folders above the file, outermost first."""
        return self.parts[:-1]

    def __str__(self) -> str:
        return "/".join(self.parts)

    @classmethod
    def parse(cls, raw: object) -> RelativePath:
        """Check a path a client gave.

        Args:
            raw (object): The argument as received.

        Returns:
            RelativePath: The checked path.

        Raises:
            Refusal: BAD_PATH for anything but a plain relative path.
        """
        if not isinstance(raw, str) or not raw or len(raw) > MAX_PATH_LENGTH:
            raise Refusal(CommonCategory.BAD_PATH)
        if "\0" in raw or "\\" in raw or raw.startswith("/"):
            raise Refusal(CommonCategory.BAD_PATH)
        parts = tuple(raw.split("/"))
        if len(parts) > MAX_DEPTH or any(
            part in ("", ".", "..") or part[0] == "." for part in parts
        ):
            raise Refusal(CommonCategory.BAD_PATH)
        return cls(parts)
