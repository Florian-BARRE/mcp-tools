# ====== Code Summary ======
# Behaviour of BearerAuth: no guard without a usable key; a WebSocket without the key is closed
# before it reaches the app; lifespan events pass.

# ====== Standard Library Imports ======
import asyncio

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import BearerAuth


@pytest.mark.parametrize("keys", [(), ("",), ("a", "")])
def test_needs_non_empty_keys(keys):
    with pytest.raises(ValueError):
        BearerAuth(object(), keys)


class _RecordingApp:
    def __init__(self):
        self.scopes = []

    async def __call__(self, scope, receive, send):
        self.scopes.append(scope["type"])


def _run(gate, scope):
    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {}

    asyncio.run(gate(scope, receive, send))
    return sent


def test_websocket_without_key_is_closed():
    app = _RecordingApp()
    sent = _run(BearerAuth(app, ("k",)), {"type": "websocket", "headers": []})
    assert sent == [{"type": "websocket.close", "code": 1008}] and app.scopes == []


def test_websocket_with_key_and_lifespan_pass():
    app = _RecordingApp()
    gate = BearerAuth(app, ("k",))
    _run(gate, {"type": "websocket", "headers": [(b"authorization", b"Bearer k")]})
    _run(gate, {"type": "lifespan"})
    assert app.scopes == ["websocket", "lifespan"]
