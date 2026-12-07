# ====== Code Summary ======
# AccountSettings: the checked mailbox account (server, login, password, timeout, drafts folder,
# sender identities); AccountSettingsReader reads it from IMAP_MAIL_ACCOUNT_* and its neighbours
# with the shared SettingsChecker, plus the checks it lacks (the timeout's range, the identities
# being addresses). Problems name the variable, never its value.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from email.utils import parseaddr
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import SettingsChecker

# ====== Constants ======
ACCOUNT_PREFIX: Final[str] = "IMAP_MAIL_"
DEFAULT_IMAP_PORT: Final[int] = 993
DEFAULT_TIMEOUT_S: Final[int] = 30
TIMEOUT_RANGE: Final[tuple[int, int]] = (5, 120)


@dataclass(frozen=True)
class AccountSettings:
    """The mailbox account.

    Attributes:
        host (str): The IMAP server.
        port (int): Its implicit-TLS port.
        user (str): The login.
        password (str): The password (never shown).
        timeout_seconds (int): The limit of every socket operation.
        drafts_folder (str | None): Where drafts go; None finds the \\Drafts folder.
        from_address (str): The default sender identity.
        from_addresses (tuple[str, ...]): The other identities a client may pick.
    """

    host: str
    port: int
    user: str
    password: str = field(repr=False)
    timeout_seconds: int
    drafts_folder: str | None
    from_address: str
    from_addresses: tuple[str, ...]


class AccountSettingsReader:
    """Read the mailbox account.

    Args:
        checker (SettingsChecker): The checker collecting the shared problems.
        raw (Mapping[str, str]): The raw settings, for the checks the checker lacks.
    """

    _checker: SettingsChecker
    _raw: Mapping[str, str]
    _problems: list[str]

    def __init__(self, checker: SettingsChecker, raw: Mapping[str, str]) -> None:
        self._checker = checker
        self._raw = raw
        self._problems = []

    # =======================
    #   Private Methods
    # =======================
    def _value(self, suffix: str) -> str:
        value = self._raw.get(f"{ACCOUNT_PREFIX}{suffix}")
        return value.strip() if isinstance(value, str) else ""

    def _address(self, suffix: str, value: str) -> None:
        """Record a problem when `value` is not one address (without quoting it)."""
        _name, spec = parseaddr(value)
        local, at, domain = spec.rpartition("@")
        if not (at and local and domain) or any(ord(char) < 32 for char in value):
            self._problems.append(f"{ACCOUNT_PREFIX}{suffix} holds an invalid address")

    def _timeout(self) -> int:
        name = f"{ACCOUNT_PREFIX}IMAP_TIMEOUT_S"
        value = self._checker.positive_int(name, DEFAULT_TIMEOUT_S)
        low, high = TIMEOUT_RANGE
        if value and not low <= value <= high:
            self._problems.append(f"{name} must be between {low} and {high} seconds")
        return value

    # =======================
    #   Public Methods
    # =======================
    @property
    def problems(self) -> list[str]:
        """The problems of the checks the shared checker lacks."""
        return list(self._problems)

    def read(self) -> AccountSettings:
        """The account (meaningless until both the checker and `problems` are clean)."""
        prefix = ACCOUNT_PREFIX
        user = self._checker.text(f"{prefix}ACCOUNT_USER")
        from_address = self._checker.text(f"{prefix}FROM_ADDRESS", default=user)
        if from_address:
            self._address("FROM_ADDRESS", from_address)
        identities = tuple(
            item.strip() for item in self._value("FROM_ADDRESSES").split(",") if item.strip()
        )
        for identity in identities:
            self._address("FROM_ADDRESSES", identity)
        host = self._checker.host(f"{prefix}ACCOUNT_HOST", "")
        if not self._value("ACCOUNT_HOST"):
            self._problems.append(f"{prefix}ACCOUNT_HOST is missing")
        return AccountSettings(
            host=host,
            port=self._checker.port(f"{prefix}ACCOUNT_PORT", DEFAULT_IMAP_PORT),
            user=user,
            password=self._checker.secret(f"{prefix}ACCOUNT_PASSWORD"),
            timeout_seconds=self._timeout(),
            drafts_folder=self._value("DRAFTS_FOLDER") or None,
            from_address=from_address,
            from_addresses=identities,
        )
