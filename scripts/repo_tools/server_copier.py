# ====== Code Summary ======
# ServerCopier: starts a new server by copying server-template under a new name, renaming its four
# spellings (server-template, server_template, SERVER_TEMPLATE, ServerTemplate) in paths and
# contents. It refuses an invalid or existing name and copies no local state (environments, caches,
# the lock). The name is reserved first (mkdir, which fails if anything has it), the copy is built
# in a hidden sibling folder, then renamed over the empty reservation in one step: the new folder is
# either complete or absent, and a failed copy leaves nothing, so the same command can run again.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .repository import TEMPLATE, Repository

# ====== Constants ======
_SKIPPED: Final[frozenset[str]] = frozenset(
    {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "uv.lock", ".env"}
)


class ServerCopier:
    """Copy the template into a new server folder.

    Args:
        repository (Repository): The checkout.
    """

    _repository: Repository

    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    @staticmethod
    def _spellings(name: str) -> list[tuple[str, str]]:
        """The template's spellings and their replacement, longest first."""
        words = name.split("-")
        return [
            ("server-template", name),
            ("server_template", "_".join(words)),
            ("SERVER_TEMPLATE", "_".join(words).upper()),
            ("ServerTemplate", "".join(word.capitalize() for word in words)),
        ]

    @staticmethod
    def _rename(text: str, spellings: list[tuple[str, str]]) -> str:
        for old, new in spellings:
            text = text.replace(old, new)
        return text

    def _fill(self, source: Path, building: Path, name: str) -> None:
        """Write the renamed copy of `source` into `building`."""
        spellings = self._spellings(name)
        for path in sorted(source.rglob("*")):
            relative = path.relative_to(source)
            if _SKIPPED.intersection(relative.parts) or path.is_dir():
                continue
            destination = building / self._rename(str(relative), spellings)
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                destination.write_text(
                    self._rename(path.read_text(encoding="utf-8"), spellings), encoding="utf-8"
                )
            except UnicodeDecodeError:
                shutil.copyfile(path, destination)

    def copy(self, name: str) -> Path:
        """Create the server `name` from the template.

        Args:
            name (str): The new project's folder name (lower-case words joined by '-').

        Returns:
            Path: The new folder.

        Raises:
            ValueError: If the name is invalid, reserved or already taken.
        """
        if not Repository.is_project_name(name) or name in ("common", TEMPLATE):
            raise ValueError(f"invalid server name: {name} (lower-case words joined by '-')")
        root = self._repository.root
        target = root / name
        try:
            os.mkdir(target)
        except FileExistsError:
            raise ValueError(f"{name} already exists") from None
        building: Path | None = None
        try:
            building = Path(tempfile.mkdtemp(prefix=f".{name}.", dir=root))
            self._fill(root / TEMPLATE, building, name)
            # rename(2) replaces an empty folder only: our own reservation, still empty.
            os.rename(building, target)
        except BaseException:
            if building is not None:
                shutil.rmtree(building, ignore_errors=True)
            os.rmdir(target)
            raise
        return target
