# ====== Code Summary ======
# ServerCli: the same command line for every server.
#   <server> serve            check the settings and the server's dependencies, then serve HTTP
#   <server> check            check the settings and the server's dependencies, then exit
#   <server> health           ask the running server its liveness (Docker HEALTHCHECK)
#   <server> purge --days N   remove the task folders untouched for N days (systemd timer)
# Exit codes: 0 done, 1 refused settings or failed check or partial purge, 2 usage error.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Internal Project Imports ======
from ..http_app import HttpAppBuilder
from ..observability import LogSetup
from ..purge import TaskPurger
from ..settings import ConfigError

# ====== Local Project Imports ======
from .check_outcome import CheckOutcome
from .health_probe import HealthProbe
from .server_program import ServerProgram
from .uvicorn_runner import UvicornRunner

# ====== Constants ======
EXIT_OK: Final[int] = 0
EXIT_FAILED: Final[int] = 1
MAX_PURGE_DAYS: Final[int] = 3650


class ServerCli(LoggerClass):
    """Run one server's command line.

    Args:
        program (ServerProgram): The server.
        runner (UvicornRunner | None): Serves the app (the tests pass a fake).
        probe (HealthProbe | None): Probes the running server (the tests pass a fake).
        log_setup (LogSetup | None): Installs the log sinks (the tests pass one that keeps theirs).
    """

    _program: ServerProgram
    _runner: UvicornRunner
    _probe: HealthProbe
    _log_setup: LogSetup | None

    def __init__(
        self,
        program: ServerProgram,
        *,
        runner: UvicornRunner | None = None,
        probe: HealthProbe | None = None,
        log_setup: LogSetup | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._program = program
        self._runner = runner or UvicornRunner()
        self._probe = probe or HealthProbe()
        self._log_setup = log_setup

    # =======================
    #   Private Methods
    # =======================
    def _parse(self, argv: list[str] | None) -> argparse.Namespace:
        """Parse the command line (argparse exits with 2 on a usage error)."""
        parser = argparse.ArgumentParser(prog=self._program.name)
        parser.add_argument(
            "--version", action="version", version=f"{self._program.name} {self._program.version}"
        )
        commands = parser.add_subparsers(dest="command", required=True)
        commands.add_parser("serve", help="check, then serve HTTP")
        commands.add_parser("check", help="check the settings and the dependencies, then exit")
        commands.add_parser("health", help="probe the running server")
        purge = commands.add_parser("purge", help="remove the task folders untouched for N days")
        purge.add_argument(
            "--days",
            type=int,
            required=True,
            choices=range(1, MAX_PURGE_DAYS + 1),
            metavar=f"1..{MAX_PURGE_DAYS}",
        )
        return parser.parse_args(argv)

    def _startup(self) -> bool:
        """Run the server's own check; False when serving must not go on."""
        outcome = self._program.startup_check()
        if outcome is CheckOutcome.FAILED:
            self.logger.error("startup check failed: see the lines above")
            return False
        if outcome is CheckOutcome.DEFERRED:
            self.logger.warning("startup check deferred: a dependency is unavailable for now")
        return True

    def _serve(self) -> int:
        """Check, build the app and serve until stopped."""
        if not self._startup():
            return EXIT_FAILED
        settings = self._program.server_settings()
        app = HttpAppBuilder(self._program.name, self._program.version).build(
            settings, self._program.tool_sets()
        )
        self.logger.info(f"serving (host={settings.host}, port={settings.port})")
        self._runner.run(app, settings.host, settings.port)
        return EXIT_OK

    def _check(self) -> int:
        """Check and exit."""
        if not self._startup():
            return EXIT_FAILED
        self.logger.info("check passed")
        return EXIT_OK

    def _health(self) -> int:
        """Probe the running server."""
        settings = self._program.server_settings()
        return EXIT_OK if self._probe.alive(settings.host, settings.port) else EXIT_FAILED

    def _purge(self, days: int) -> int:
        """Remove the stale task folders."""
        report = TaskPurger(self._program.task_roots()).purge(days)
        return EXIT_OK if report.succeeded else EXIT_FAILED

    # =======================
    #   Public Methods
    # =======================
    def run(self, argv: list[str] | None = None) -> int:
        """Run the command line.

        Args:
            argv (list[str] | None): The arguments after the program name (sys.argv when None).

        Returns:
            int: The process exit code.
        """
        args = self._parse(argv)
        if self._log_setup is not None:
            self._log_setup.install()
        self.logger.info(
            f"START {args.command} (server={self._program.name}, version={self._program.version})"
        )
        try:
            self._program.load_settings()
        except ConfigError as err:
            self.logger.error(f"configuration refused: {err}")
            return EXIT_FAILED
        if args.command == "serve":
            code = self._serve()
        elif args.command == "check":
            code = self._check()
        elif args.command == "health":
            code = self._health()
        else:
            code = self._purge(args.days)
        self.logger.info(f"END {args.command} (exit={code})")
        return code
