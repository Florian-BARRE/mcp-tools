# ====== Code Summary ======
# ServerSettings: what every server needs to serve HTTP (address, port, the bearer keys its
# clients send, the Host headers accepted), read with a SettingsChecker from the variables
# `<PREFIX>HOST`, `<PREFIX>PORT`, `<PREFIX>MCP_TOKEN` (or `_FILE`), `<PREFIX>MCP_TOKEN_NEXT` (or
# `_FILE`) and `<PREFIX>ALLOWED_HOSTS`.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

# ====== Local Project Imports ======
from .settings_checker import SettingsChecker

# ====== Constants ======
DEFAULT_HOST: Final[str] = "127.0.0.1"
DEFAULT_ALLOWED_HOSTS: Final[tuple[str, ...]] = ("127.0.0.1", "localhost")


@dataclass(frozen=True)
class ServerSettings:
    """The HTTP side of a server.

    Attributes:
        host (str): The address to listen on (loopback by default; `0.0.0.0` inside a container).
        port (int): The port to listen on.
        mcp_keys (tuple[str, ...]): The accepted bearer keys: the current one, then
            the next one during a rotation.
        allowed_hosts (tuple[str, ...]): The Host headers accepted (any port), against
            DNS rebinding.
    """

    host: str
    port: int
    mcp_keys: tuple[str, ...] = field(repr=False)
    allowed_hosts: tuple[str, ...]

    @classmethod
    def read(cls, checker: SettingsChecker, prefix: str) -> ServerSettings:
        """Read the HTTP settings of the server whose variables start with `prefix`.

        Args:
            checker (SettingsChecker): The checker collecting the problems.
            prefix (str): The server's variable prefix, with its trailing underscore
                (`DROPBOX_`).

        Returns:
            ServerSettings: The settings (meaningless until `checker.raise_if_problems()` passed).
        """
        current = checker.secret(f"{prefix}MCP_TOKEN")
        upcoming = checker.secret(f"{prefix}MCP_TOKEN_NEXT", required=False)
        return cls(
            host=checker.host(f"{prefix}HOST", DEFAULT_HOST),
            port=checker.port(f"{prefix}PORT"),
            mcp_keys=tuple(key for key in (current, upcoming) if key),
            allowed_hosts=checker.host_list(f"{prefix}ALLOWED_HOSTS", DEFAULT_ALLOWED_HOSTS),
        )
