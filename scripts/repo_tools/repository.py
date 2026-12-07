# ====== Code Summary ======
# Repository: the mcp-tools checkout and its projects. A project is a root folder holding a
# pyproject.toml; `common` is the shared brick, every other project is a server.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from pathlib import Path
from typing import Final

# ====== Constants ======
COMMON: Final[str] = "common"
TEMPLATE: Final[str] = "server-template"
PROJECT_FILE: Final[str] = "pyproject.toml"
_PROJECT_NAME: Final[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")


class Repository:
    """One checkout of mcp-tools.

    Args:
        root (Path): The repository's root folder.
    """

    root: Path

    def __init__(self, root: Path) -> None:
        self.root = root

    @staticmethod
    def is_project_name(name: str) -> bool:
        """Whether `name` is a valid project folder name (lower-case words joined by '-')."""
        return _PROJECT_NAME.fullmatch(name) is not None

    def projects(self) -> list[str]:
        """Every project folder, sorted; each name checked before anything (the CI) uses it.

        Raises:
            ValueError: If a folder holding a pyproject.toml has an invalid project name.
        """
        names = sorted(
            path.parent.name
            for path in self.root.glob(f"*/{PROJECT_FILE}")
            if not path.parent.name.startswith(".")
        )
        invalid = [name for name in names if not self.is_project_name(name)]
        if invalid:
            raise ValueError(f"invalid project folder names: {invalid!r}")
        return names

    def servers(self) -> list[str]:
        """Every project but the shared brick."""
        return [name for name in self.projects() if name != COMMON]

    def project_path(self, name: str) -> Path:
        """The folder of project `name`.

        Raises:
            ValueError: If `name` is not a project of this repository.
        """
        if name not in self.projects():
            raise ValueError(f"not a project of this repository: {name}")
        return self.root / name
