# ====== Code Summary ======
# ChangeDetector: which projects a change must check. A project is checked when the change touches
# its folder; every project is checked when the change touches common/, the repository scripts or
# the CI.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Local Project Imports ======
from .repository import COMMON

# ====== Constants ======
# A change under these paths can break any project.
SHARED_PREFIXES: Final[tuple[str, ...]] = (f"{COMMON}/", "scripts/", ".github/")


class ChangeDetector:
    """Map changed files to the projects to check.

    Args:
        projects (list[str]): Every project of the repository.
    """

    _projects: list[str]

    def __init__(self, projects: list[str]) -> None:
        self._projects = sorted(projects)

    def projects_to_check(self, changed_files: list[str]) -> list[str]:
        """The projects a change touches, all of them when it touches a shared path.

        Args:
            changed_files (list[str]): Paths relative to the repository root, '/' separated.

        Returns:
            list[str]: The projects to check, sorted.
        """
        if any(path.startswith(SHARED_PREFIXES) for path in changed_files):
            return list(self._projects)
        touched = {path.split("/", 1)[0] for path in changed_files if "/" in path}
        return [name for name in self._projects if name in touched]
