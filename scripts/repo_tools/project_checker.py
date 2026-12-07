# ====== Code Summary ======
# ProjectChecker: the full check of one project, the same locally and in CI: the lock is current,
# the environment matches it, the code is formatted and linted, the tests pass. Stops at the first
# failure.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Local Project Imports ======
from .command_runner import CommandRunner
from .repository import Repository

# ====== Constants ======
CHECKS: Final[tuple[tuple[str, ...], ...]] = (
    ("uv", "lock", "--check"),
    ("uv", "sync", "--locked"),
    ("uv", "run", "--no-sync", "ruff", "format", "--check"),
    ("uv", "run", "--no-sync", "ruff", "check"),
    ("uv", "run", "--no-sync", "pytest", "-q"),
)


class ProjectChecker:
    """Check projects of a repository.

    Args:
        repository (Repository): The checkout.
        runner (CommandRunner): Runs the commands.
    """

    _repository: Repository
    _runner: CommandRunner

    def __init__(self, repository: Repository, runner: CommandRunner) -> None:
        self._repository = repository
        self._runner = runner

    def check(self, project: str) -> bool:
        """Run every check of `project`, in order, until one fails.

        Raises:
            ValueError: If `project` is not a project of the repository.
        """
        folder = self._repository.project_path(project)
        return all(self._runner.run(list(command), cwd=folder) for command in CHECKS)
