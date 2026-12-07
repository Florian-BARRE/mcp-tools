# ====== Code Summary ======
# BearerAuth: refuses every HTTP request without `Authorization: Bearer <key>`, one of the keys
# the server accepts, compared in constant time. The header is never logged nor echoed.

# ====== Standard Library Imports ======
from __future__ import annotations

import hmac
from collections.abc import MutableMapping
from typing import Any, Final

# ====== Local Project Imports ======
from .json_reply import JsonReply

# ====== Constants ======
# WebSocket close code for a refused connection (RFC 6455, policy violation).
_POLICY_VIOLATION: Final[int] = 1008


class BearerAuth:
    """The bearer-key gate in front of the MCP endpoint.

    Args:
        app (Any): The inner ASGI app.
        keys (tuple[str, ...]): The accepted keys (at least one).

    Raises:
        ValueError: If no key, or an empty key, is given.
    """

    _app: Any
    _expected: tuple[bytes, ...]

    def __init__(self, app: Any, keys: tuple[str, ...]) -> None:
        if not keys or not all(keys):
            raise ValueError("BearerAuth needs at least one non-empty key")
        self._app = app
        self._expected = tuple(f"Bearer {key}".encode() for key in keys)

    # =======================
    #   Private Methods
    # =======================
    def _accepts(self, given: bytes) -> bool:
        """Whether `given` is one of the keys; every key is compared, so the time tells nothing."""
        matches = [hmac.compare_digest(given, expected) for expected in self._expected]
        return any(matches)

    # =======================
    #   Public Methods
    # =======================
    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        # Lifespan events pass; every connection (HTTP or WebSocket) needs a key.
        if scope["type"] in ("http", "websocket"):
            headers = dict(scope.get("headers") or [])
            if not self._accepts(headers.get(b"authorization", b"")):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": _POLICY_VIOLATION})
                else:
                    await JsonReply.send(send, 401, {"error": "unauthorized"})
                return
        await self._app(scope, receive, send)
