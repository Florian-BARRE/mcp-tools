# ====== Code Summary ======
# The `dropbox` command, the composition root: it reads RUNTIME_CONFIG once, checks it,
# builds the objects bottom-up and hands them to the shared command line (serve | check | health |
# purge). Its startup check proves Dropbox accepts the authorization and resolves the allowed
# folders: a refusal stops the server, Dropbox being unavailable only defers the check.

# ====== Standard Library Imports ======
from __future__ import annotations

import sys
from collections.abc import Mapping
from importlib.metadata import version
from pathlib import Path
from typing import Final

# ====== Third-Party Library Imports ======
import requests
from loggerplusplus import LoggerClass
from mcp_server_base import (
    CheckOutcome,
    LogSetup,
    Refusal,
    ServerCli,
    ServerProgram,
    ServerSettings,
    TaskDropArea,
    ToolSet,
)

# ====== Local Project Imports ======
from .config import RUNTIME_CONFIG, DropboxSettings, DropboxSettingsBuilder
from .libs.cursor_seal import CursorSeal
from .libs.download_store import DownloadStore
from .libs.dropbox_reader import DropboxClientFactory, DropboxReader
from .libs.public_models import DropboxCategory
from .libs.root_policy import AllowedRoots, PathSyntax
from .tools import DropboxTools

NAME: Final[str] = "dropbox"
# The installed distribution: not `dropbox`, which is the Dropbox SDK this server depends on.
DISTRIBUTION: Final[str] = "mcp-tools-dropbox"
# Dropbox down or slowing us down: serve; the tools refuse until the roots resolve on a call.
_DEFERRABLE: Final[frozenset[DropboxCategory]] = frozenset(
    {DropboxCategory.DROPBOX_UNAVAILABLE, DropboxCategory.RATE_LIMITED}
)


class DropboxProgram(ServerProgram, LoggerClass):
    """dropbox, as the shared command line runs it.

    Args:
        raw (Mapping[str, str]): The raw settings (`RUNTIME_CONFIG.to_dict()`; a dict in tests).
        session (requests.Session | None): The HTTP session of the Dropbox client; the SDK's own
            when None (the tests and the smoke image pass one whose transport is a fake Dropbox).
    """

    _raw: Mapping[str, str]
    _session: requests.Session | None
    _settings: DropboxSettings | None
    _reader: DropboxReader | None

    def __init__(self, raw: Mapping[str, str], session: requests.Session | None = None) -> None:
        LoggerClass.__init__(self)
        self._raw = raw
        self._session = session
        self._settings = None
        self._reader = None

    # =======================
    #   Private Methods
    # =======================
    @property
    def _checked(self) -> DropboxSettings:
        if self._settings is None:
            raise RuntimeError("load_settings() must succeed first")
        return self._settings

    @property
    def _dropbox(self) -> DropboxReader:
        """The one reader of the process (its resolved roots and cursor key live with it)."""
        if self._reader is None:
            account = self._checked.dropbox
            client = DropboxClientFactory(
                app_key=account.app_key,
                app_secret=account.app_secret,
                refresh_token=account.refresh_token,
                timeout_s=account.timeout_s,
                user_agent=f"{NAME}/{self.version}",
            ).build(self._session)
            self._reader = DropboxReader(client, AllowedRoots(account.allowed_roots), CursorSeal())
        return self._reader

    # =======================
    #   Public Methods
    # =======================
    @property
    def name(self) -> str:
        """The command's name."""
        return NAME

    @property
    def version(self) -> str:
        """The installed version."""
        return version(DISTRIBUTION)

    def load_settings(self) -> None:
        """Check the raw settings once."""
        self._settings = DropboxSettingsBuilder(PathSyntax.is_valid).build(self._raw)

    def server_settings(self) -> ServerSettings:
        """The HTTP settings."""
        return self._checked.server

    def task_roots(self) -> tuple[Path, ...]:
        """The drop root (this server keeps no outbox)."""
        return self._checked.task_area.roots

    def startup_check(self) -> CheckOutcome:
        """Dropbox accepts the authorization and every allowed folder resolves to a folder.

        Nothing the account returns is shown: only the public category of a failure.
        """
        try:
            self._dropbox.check_authorization()
            self._dropbox.resolve_roots()
        except Refusal as refusal:
            if refusal.category in _DEFERRABLE:
                self.logger.warning(f"startup check deferred: {refusal.category.value}")
                return CheckOutcome.DEFERRED
            self.logger.error(f"startup check refused: {refusal.public_text()}")
            return CheckOutcome.FAILED
        except Exception as err:  # noqa: BLE001 - the startup boundary: its type alone is logged
            self.logger.error(f"startup check failed unexpectedly ({type(err).__name__})")
            return CheckOutcome.FAILED
        roots = len(self._checked.dropbox.allowed_roots) or "all"
        self.logger.info(f"startup check: Dropbox authorization accepted (folders={roots})")
        return CheckOutcome.PASSED

    def tool_sets(self) -> list[ToolSet]:
        """Build the tools, bottom-up: the reader, the task folders, then the tools."""
        area = self._checked.task_area
        store = DownloadStore(
            TaskDropArea(area.drop_root, area.max_file_bytes), area.max_file_bytes
        )
        return [DropboxTools(self._dropbox, store, str(area.drop_root))]


def main(argv: list[str] | None = None, session: requests.Session | None = None) -> int:
    """Run the command line; returns the process exit code.

    Args:
        argv (list[str] | None): The arguments after the program name (sys.argv when None).
        session (requests.Session | None): The Dropbox client's HTTP session (the smoke image's
            fake Dropbox); the SDK's own when None.
    """
    program = DropboxProgram(RUNTIME_CONFIG.to_dict(), session)
    return ServerCli(program, log_setup=LogSetup()).run(argv)


if __name__ == "__main__":
    sys.exit(main())
