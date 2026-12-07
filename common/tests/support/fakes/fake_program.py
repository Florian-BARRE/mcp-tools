# ====== Code Summary ======
# FakeProgram, FakeRunner, FakeProbe: in-memory doubles of a server, of uvicorn and of the liveness
# probe, so ServerCli is tested without a network or a process.

# ====== Standard Library Imports ======
from __future__ import annotations

from pathlib import Path
from typing import Any

# ====== Third-Party Library Imports ======
from mcp_server_base import (
    CheckOutcome,
    ConfigError,
    HealthProbe,
    ServerProgram,
    ServerSettings,
    ToolSet,
    UvicornRunner,
)

SECRET_KEY = "fake-key-0123456789"


class FakeProgram(ServerProgram):
    """A server whose settings, check and roots are given by the test."""

    def __init__(
        self,
        *,
        roots: tuple[Path, ...] = (),
        config_problems: list[str] | None = None,
        outcome: CheckOutcome = CheckOutcome.PASSED,
    ) -> None:
        self._roots = roots
        self._config_problems = config_problems
        self._outcome = outcome
        self.loaded = False

    @property
    def name(self) -> str:
        return "fake-server"

    @property
    def version(self) -> str:
        return "1.2.3"

    def load_settings(self) -> None:
        if self._config_problems:
            raise ConfigError(self._config_problems)
        self.loaded = True

    def server_settings(self) -> ServerSettings:
        return ServerSettings("127.0.0.1", 18080, (SECRET_KEY,), ("127.0.0.1",))

    def task_roots(self) -> tuple[Path, ...]:
        return self._roots

    def tool_sets(self) -> list[ToolSet]:
        return []

    def startup_check(self) -> CheckOutcome:
        return self._outcome


class FakeRunner(UvicornRunner):
    """Records the app it was asked to serve instead of serving it."""

    def __init__(self) -> None:
        self.calls: list[tuple[Any, str, int]] = []

    def run(self, app: Any, host: str, port: int) -> None:
        self.calls.append((app, host, port))


class FakeProbe(HealthProbe):
    """Answers the liveness probe with a fixed result."""

    def __init__(self, alive: bool) -> None:
        self._alive = alive
        self.calls: list[tuple[str, int]] = []

    def alive(self, host: str, port: int) -> bool:
        self.calls.append((host, port))
        return self._alive
