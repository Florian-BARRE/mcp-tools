# ====== Code Summary ======
# SettingsChecker: turns the raw strings of a server's RUNTIME_CONFIG into typed values, collecting
# every problem instead of stopping at the first one. A problem names the variable and a fixed
# reason, never the value. A secret may be given directly or as a file (`<NAME>_FILE`, for Docker
# secrets).

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .config_error import ConfigError

# ====== Constants ======
FILE_SUFFIX: Final[str] = "_FILE"
MAX_SECRET_FILE_BYTES: Final[int] = 4096
MAX_PORT: Final[int] = 65535
# Digits only, and few of them: int() of a huge string raises with the value inside its message.
_POSITIVE_INT: Final[re.Pattern[str]] = re.compile(r"[0-9]{1,12}")
_HOST: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9.:\[\]-]{1,253}")


class SettingsChecker:
    """Read and check raw settings, reporting every problem at once.

    Args:
        raw (Mapping[str, str]): Variable name to raw value
            (`RUNTIME_CONFIG.to_dict()`, or a dict in tests).
            A missing name and an empty value are the same: not set.
    """

    _raw: Mapping[str, str]
    _problems: list[str]

    def __init__(self, raw: Mapping[str, str]) -> None:
        self._raw = raw
        self._problems = []

    # =======================
    #   Private Methods
    # =======================
    def _value(self, name: str) -> str:
        """The stripped raw value, '' when not set."""
        value = self._raw.get(name)
        return value.strip() if isinstance(value, str) else ""

    def _problem(self, name: str, reason: str) -> None:
        self._problems.append(f"{name} {reason}")

    def _read_secret_file(self, name: str, raw_path: str) -> str:
        """The content of a secret file, stripped; a problem when unreadable, empty or too large."""
        try:
            with open(raw_path, "rb") as handle:
                data = handle.read(MAX_SECRET_FILE_BYTES + 1)
        except OSError:
            self._problem(name, "is not a readable file")
            return ""
        if len(data) > MAX_SECRET_FILE_BYTES:
            self._problem(name, f"is larger than {MAX_SECRET_FILE_BYTES} bytes")
            return ""
        try:
            value = data.decode("utf-8").strip()
        except UnicodeDecodeError:
            self._problem(name, "is not UTF-8 text")
            return ""
        if not value:
            self._problem(name, "is an empty file")
        return value

    # =======================
    #   Public Methods
    # =======================
    def text(self, name: str, default: str | None = None) -> str:
        """A non-empty text, or `default` when not set.

        Args:
            name (str): The variable.
            default (str | None): The value when not set; None makes the variable required.

        Returns:
            str: The value ('' when a required variable is missing: the problem is recorded).
        """
        value = self._value(name)
        if value:
            return value
        if default is None:
            self._problem(name, "is missing")
            return ""
        return default

    def secret(self, name: str, required: bool = True) -> str:
        """A secret, given as `<name>` or as a file named by `<name>_FILE`, never both.

        Args:
            name (str): The variable (its name should contain TOKEN or SECRET so displays mask it).
            required (bool): Whether a missing secret is a problem.

        Returns:
            str: The secret ('' when missing or unusable).
        """
        direct = self._value(name)
        file_name = f"{name}{FILE_SUFFIX}"
        raw_path = self._value(file_name)
        if direct and raw_path:
            self._problem(name, f"and {file_name} are both set: keep one")
            return ""
        if raw_path:
            return self._read_secret_file(file_name, raw_path)
        if not direct and required:
            self._problem(name, f"is missing (or {file_name})")
        return direct

    def positive_int(self, name: str, default: int | None = None) -> int:
        """A whole number of at least 1, or `default` when not set.

        Returns:
            int: The value (0 when missing or unusable: the problem is recorded).
        """
        raw = self._value(name)
        if not raw:
            if default is None:
                self._problem(name, "is missing")
                return 0
            return default
        if not _POSITIVE_INT.fullmatch(raw) or int(raw) == 0:
            self._problem(name, "must be a positive whole number")
            return 0
        return int(raw)

    def port(self, name: str, default: int | None = None) -> int:
        """A TCP port (1 to 65535), or `default` when not set."""
        value = self.positive_int(name, default)
        if value > MAX_PORT:
            self._problem(name, f"must be a port, at most {MAX_PORT}")
            return 0
        return value

    def host_list(self, name: str, default: tuple[str, ...]) -> tuple[str, ...]:
        """Comma-separated host names or addresses, or `default` when not set."""
        raw = self._value(name)
        if not raw:
            return default
        hosts = tuple(item.strip() for item in raw.split(",") if item.strip())
        if not hosts or not all(_HOST.fullmatch(host) for host in hosts):
            self._problem(name, "must be host names or addresses separated by commas")
            return default
        return hosts

    def host(self, name: str, default: str) -> str:
        """One host name or address to listen on, or `default` when not set."""
        raw = self._value(name)
        if not raw:
            return default
        if not _HOST.fullmatch(raw):
            self._problem(name, "must be a host name or an address")
            return default
        return raw

    def writable_dir(self, name: str) -> Path:
        """An existing folder this process may write into."""
        raw = self.text(name)
        if raw and not (os.path.isdir(raw) and os.access(raw, os.W_OK | os.X_OK)):
            self._problem(name, "is not a writable folder")
        return Path(raw)

    def readable_dir(self, name: str) -> Path:
        """An existing folder this process may read."""
        raw = self.text(name)
        if raw and not (os.path.isdir(raw) and os.access(raw, os.R_OK | os.X_OK)):
            self._problem(name, "is not a readable folder")
        return Path(raw)

    def raise_if_problems(self) -> None:
        """Stop here when anything was wrong.

        Raises:
            ConfigError: Every problem recorded so far.
        """
        if self._problems:
            raise ConfigError(self._problems)
