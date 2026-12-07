# ====== Code Summary ======
# HostGuard: the DNS-rebinding check of the MCP endpoint, done here instead of in the SDK (whose
# check logs the refused Host and Origin values): the Host header must name an allowed host, bare or
# with a port, and a request with an Origin header (a browser page) is refused. The answers are
# fixed and the log line names no value.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from collections.abc import MutableMapping
from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from .json_reply import JsonReply

# ====== Constants ======
_PORT: Final[re.Pattern[str]] = re.compile(r":[0-9]{1,5}")
_POLICY_VIOLATION: Final[int] = 1008


class HostGuard(LoggerClass):
    """Refuse requests whose Host is not allowed, or that carry an Origin.

    Args:
        app (Any): The inner ASGI app.
        hosts (tuple[str, ...]): The allowed host names or addresses (no port).
    """

    _app: Any
    _hosts: frozenset[str]

    def __init__(self, app: Any, hosts: tuple[str, ...]) -> None:
        LoggerClass.__init__(self)
        self._app = app
        self._hosts = frozenset(host.lower().strip("[]") for host in hosts)

    # =======================
    #   Private Methods
    # =======================
    def _host_allowed(self, value: str) -> bool:
        """Whether a Host header names an allowed host, bare or with a port."""
        if value.startswith("["):
            end = value.find("]")
            if end < 0:
                return False
            name, rest = value[1:end], value[end + 1 :]
        else:
            name, sep, port = value.partition(":")
            rest = sep + port
        if rest and not _PORT.fullmatch(rest):
            return False
        return name.lower() in self._hosts

    async def _refuse(
        self, scope: MutableMapping[str, Any], send: Any, status: int, error: str
    ) -> None:
        """Answer with a fixed refusal; log which check failed, never the value."""
        self.logger.warning(f"request refused by the host check ({error})")
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": _POLICY_VIOLATION})
        else:
            await JsonReply.send(send, status, {"error": error})

    # =======================
    #   Public Methods
    # =======================
    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] in ("http", "websocket"):
            headers = dict(scope.get("headers") or [])
            host = headers.get(b"host", b"").decode("latin-1")
            if not self._host_allowed(host):
                await self._refuse(scope, send, 421, "misdirected_request")
                return
            if b"origin" in headers:
                await self._refuse(scope, send, 403, "origin_refused")
                return
        await self._app(scope, receive, send)
