# ====== Code Summary ======
# JsonReply: sends one small JSON response on a raw ASGI channel (the liveness probe, the 401).

# ====== Standard Library Imports ======
from __future__ import annotations

import json
from typing import Any

# ====== Type Hints ======
JsonBody = dict[str, str]


class JsonReply:
    """Stateless helper that answers an ASGI request with a JSON body."""

    @staticmethod
    async def send(send: Any, status: int, body: JsonBody) -> None:
        """Send `body` with `status` and close the response.

        Args:
            send (Any): The ASGI send callable.
            status (int): The HTTP status.
            body (JsonBody): The JSON body (fixed texts only).
        """
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": json.dumps(body).encode()})
