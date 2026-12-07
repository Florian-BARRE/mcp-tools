# ====== Code Summary ======
# ServerProgram: the contract a server implements in its entrypoint so that ServerCli can run it.
# The program reads its settings once (`load_settings`), then hands over what the commands need.

# ====== Standard Library Imports ======
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

# ====== Internal Project Imports ======
from ..http_app import ToolSet
from ..settings import ServerSettings

# ====== Local Project Imports ======
from .check_outcome import CheckOutcome


class ServerProgram(ABC):
    """One server, as its command line sees it.

    `load_settings` is called first, once; the other methods are called only after it succeeded.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """The server's name (its command and its project folder)."""

    @property
    @abstractmethod
    def version(self) -> str:
        """The server's version."""

    @abstractmethod
    def load_settings(self) -> None:
        """Read and check the settings.

        Raises:
            ConfigError: Every problem, by variable name and fixed reason.
        """

    @abstractmethod
    def server_settings(self) -> ServerSettings:
        """The HTTP settings."""

    @abstractmethod
    def task_roots(self) -> tuple[Path, ...]:
        """The task roots the purge cleans (drop root, outbox root)."""

    @abstractmethod
    def tool_sets(self) -> list[ToolSet]:
        """Build the tool sets to serve (called by `serve` only)."""

    def startup_check(self) -> CheckOutcome:
        """Check the server's own dependencies before serving; nothing to check by default.

        Returns:
            CheckOutcome: PASSED, DEFERRED (serve anyway) or FAILED (stop).
        """
        return CheckOutcome.PASSED
