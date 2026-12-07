# ====== Code Summary ======
# DropboxSettings: the checked settings of dropbox, built from the raw strings of
# RUNTIME_CONFIG by DropboxSettingsBuilder, which reports every problem at once (common's
# checks and the Dropbox ones), by variable name and fixed reason, never a value.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import ConfigError, ServerSettings, SettingsChecker, TaskAreaSettings

# ====== Local Project Imports ======
from .dropbox_account_settings import DropboxAccountSettings

# ====== Constants ======
PREFIX: Final[str] = "DROPBOX_"
DEFAULT_TIMEOUT_S: Final[int] = 60
MAX_TIMEOUT_S: Final[int] = 300
MAX_ROOTS: Final[int] = 20


@dataclass(frozen=True)
class DropboxSettings:
    """Everything dropbox needs.

    Attributes:
        server (ServerSettings): Address, port, bearer keys, allowed hosts.
        task_area (TaskAreaSettings): The drop root and its file limit (no outbox: nothing local
            is read).
        dropbox (DropboxAccountSettings): The account, its folders and its timeout.
    """

    server: ServerSettings
    task_area: TaskAreaSettings
    dropbox: DropboxAccountSettings


class DropboxSettingsBuilder:
    """Build DropboxSettings from raw strings.

    Args:
        is_dropbox_path (Callable[[str], bool]): Whether a configured root is a plain Dropbox path
            (the entry point passes the libraries' own rule, so there is one).
    """

    _is_dropbox_path: Callable[[str], bool]

    def __init__(self, is_dropbox_path: Callable[[str], bool]) -> None:
        self._is_dropbox_path = is_dropbox_path

    # =======================
    #   Private Methods
    # =======================
    def _roots(self, raw: str, problems: list[str]) -> tuple[str, ...]:
        """The allowed roots, comma-separated, each a plain absolute Dropbox path."""
        name = f"{PREFIX}ALLOWED_ROOTS"
        roots = tuple(root.strip() for root in raw.split(",") if root.strip())
        if len(roots) > MAX_ROOTS:
            problems.append(f"{name} names more than {MAX_ROOTS} folders")
            return ()
        for number, root in enumerate(roots, start=1):
            if not self._is_dropbox_path(root):
                problems.append(
                    f"{name}: folder {number} is not a Dropbox path like '/Clients/ACME'"
                )
        return roots

    @staticmethod
    def _timeout(checker: SettingsChecker, problems: list[str]) -> int:
        """The timeout of each Dropbox request, bounded."""
        name = f"{PREFIX}TIMEOUT_S"
        timeout_s = checker.positive_int(name, DEFAULT_TIMEOUT_S)
        if timeout_s > MAX_TIMEOUT_S:
            problems.append(f"{name} must be at most {MAX_TIMEOUT_S} seconds")
        return timeout_s

    # =======================
    #   Public Methods
    # =======================
    def build(self, raw: Mapping[str, str]) -> DropboxSettings:
        """Check the raw settings.

        Args:
            raw (Mapping[str, str]): Variable name to raw value (`RUNTIME_CONFIG.to_dict()`).

        Returns:
            DropboxSettings: The checked settings.

        Raises:
            ConfigError: Every problem, by variable name and fixed reason.
        """
        checker = SettingsChecker(raw)
        own: list[str] = []
        server = ServerSettings.read(checker, PREFIX)
        task_area = TaskAreaSettings.read(checker, PREFIX, with_outbox=False)
        dropbox = DropboxAccountSettings(
            app_key=checker.text(f"{PREFIX}APP_KEY"),
            app_secret=checker.secret(f"{PREFIX}APP_SECRET"),
            refresh_token=checker.secret(f"{PREFIX}REFRESH_TOKEN"),
            allowed_roots=self._roots(checker.text(f"{PREFIX}ALLOWED_ROOTS", default=""), own),
            timeout_s=self._timeout(checker, own),
        )
        try:
            checker.raise_if_problems()
        except ConfigError as err:
            raise ConfigError([*err.problems, *own]) from None
        if own:
            raise ConfigError(own)
        return DropboxSettings(server=server, task_area=task_area, dropbox=dropbox)
