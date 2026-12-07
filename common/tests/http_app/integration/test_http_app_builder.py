# ====== Code Summary ======
# The ASGI app in-process: the liveness probe answers without a key, every other request needs one
# of the bearer keys, the MCP endpoint lists and calls the tools, and a failure reaches the client
# as its public category only.

# ====== Standard Library Imports ======
import json

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import HttpAppBuilder, ServerSettings
from starlette.testclient import TestClient
from support.fakes import SENSITIVE, EchoTools, LogCapture

KEY = "current-key-123"
NEXT_KEY = "next-key-456"
BASE = "http://127.0.0.1:8000"
MCP_HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


@pytest.fixture
def client():
    settings = ServerSettings("127.0.0.1", 8000, (KEY, NEXT_KEY), ("127.0.0.1", "localhost"))
    app = HttpAppBuilder("test-server", "9.9.9").build(settings, [EchoTools()])
    with TestClient(app, base_url=BASE) as test_client:
        yield test_client


def _rpc(client, method: str, params: dict, key: str | None = KEY, host: str | None = None):
    headers = dict(MCP_HEADERS)
    if key is not None:
        headers["authorization"] = f"Bearer {key}"
    if host is not None:
        headers["host"] = host
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return client.post("/mcp", json=body, headers=headers)


def _call(client, name: str, arguments: dict) -> dict:
    response = _rpc(client, "tools/call", {"name": name, "arguments": arguments})
    assert response.status_code == 200
    return response.json()["result"]


def test_liveness_needs_no_key(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "server": "test-server", "version": "9.9.9"}


@pytest.mark.parametrize("key", [None, "", "wrong", KEY + "x", f"{KEY} "])
def test_every_other_request_needs_a_key(client, key):
    response = _rpc(client, "tools/list", {}, key=key)
    assert response.status_code == 401
    assert response.json() == {"error": "unauthorized"}
    assert client.post("/api/health").status_code == 401


def test_tools_are_listed_and_called_with_either_key(client):
    names = {tool["name"] for tool in _rpc(client, "tools/list", {}).json()["result"]["tools"]}
    assert names == {"echo", "refuse", "explode"}
    assert _rpc(client, "tools/list", {}, key=NEXT_KEY).status_code == 200
    result = _call(client, "echo", {"text": "hi"})
    assert result["isError"] is False
    assert json.loads(result["content"][0]["text"]) == {"text": "hi"}


def test_refusal_reaches_the_client_as_its_category(client):
    result = _call(client, "refuse", {"task": "x"})
    assert result["isError"] is True
    assert "bad_task: task is your task id" in result["content"][0]["text"]


def test_unexpected_error_never_leaks(client):
    with LogCapture() as logs:
        result = _call(client, "explode", {})
    text = result["content"][0]["text"]
    assert result["isError"] is True and "internal_error: " in text
    assert SENSITIVE not in text and "sk-live" not in logs.text and "/srv/private" not in logs.text


def test_a_foreign_host_header_is_refused(client):
    response = _rpc(client, "tools/list", {}, host="evil.example")
    assert response.status_code == 421
