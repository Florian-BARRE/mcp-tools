# ====== Code Summary ======
# HealthEndpoint: the outermost ASGI layer. It answers `GET /api/health` before any authentication
# (for systemd, Docker and an MCP gateway to see the server alive) and passes everything else to
# the inner app.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any, Final

# ====== Local Project Imports ======
from .json_reply import JsonReply

# ====== Constants ======
HEALTH_PATH: Final[str] = "/api/health"


class HealthEndpoint:
    """Answer the liveness probe; delegate the rest.

    Args:
        app (Any): The inner ASGI app.
        server (str): The server's name, shown by the probe.
        version (str): The server's version, shown by the probe.
    """

    _app: Any
    _body: dict[str, str]

    def __init__(self, app: Any, server: str, version: str) -> None:
        self._app = app
        self._body = {"status": "ok", "server": server, "version": version}

    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        is_probe = (
            scope["type"] == "http"
            and scope.get("path") == HEALTH_PATH
            and scope.get("method", "GET") == "GET"
        )
        if is_probe:
            await JsonReply.send(send, 200, self._body)
            return
        await self._app(scope, receive, send)
