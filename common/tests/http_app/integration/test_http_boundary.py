# ====== Code Summary ======
# The HTTP/MCP boundary never repeats what a client sent: a refused Host or Origin, a body that is
# not JSON or not JSON-RPC, a wrong content type: each gets a fixed answer, and neither the answer
# nor any log line (ours or the libraries') holds the fake values sent.

# ====== Standard Library Imports ======
import json
import logging
from collections.abc import Iterator

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import HttpAppBuilder, ServerSettings
from mcp_server_base.http_app import ErrorBodyGuard
from mcp_server_base.observability import ThirdPartyLogs
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from support.fakes import EchoTools, LogCapture

KEY = "current-key-123"
FAKE = "fake-value-zq81"
BASE = "http://127.0.0.1:8000"
HEADERS = {
    "accept": "application/json, text/event-stream",
    "content-type": "application/json",
    "authorization": f"Bearer {KEY}",
}


@pytest.fixture
def logs() -> Iterator[LogCapture]:
    root = logging.getLogger()
    saved = (root.handlers[:], root.level)
    ThirdPartyLogs.install("DEBUG")
    with LogCapture() as capture:
        yield capture
    root.handlers[:] = saved[0]
    root.setLevel(saved[1])


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = ServerSettings("127.0.0.1", 8000, (KEY,), ("127.0.0.1", "localhost", "::1"))
    app = HttpAppBuilder("test-server", "9.9.9").build(settings, [EchoTools()])
    with TestClient(app, base_url=BASE) as test_client:
        yield test_client


def _post(client: TestClient, body: bytes, **extra: str):
    return client.post("/mcp", content=body, headers={**HEADERS, **extra})


def _list_tools() -> bytes:
    return json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "LOCALHOST", "localhost:1", "[::1]:8000"])
def test_allowed_hosts_pass(client, host):
    assert _post(client, _list_tools(), host=host).status_code == 200


@pytest.mark.parametrize(
    "host",
    [f"{FAKE}.example", f"127.0.0.1:{FAKE}", "127.0.0.1:8000:1", "", f"[::1]{FAKE}", "[::1"],
)
def test_a_refused_host_is_never_repeated(client, logs, host):
    response = _post(client, _list_tools(), host=host)
    assert (response.status_code, response.json()) == (421, {"error": "misdirected_request"})
    assert FAKE not in logs.text and "request refused by the host check" in logs.text


def test_an_origin_is_refused_without_repeating_it(client, logs):
    response = _post(client, _list_tools(), origin=f"http://{FAKE}.example")
    assert (response.status_code, response.json()) == (403, {"error": "origin_refused"})
    assert FAKE not in logs.text


def test_a_websocket_with_a_foreign_host_is_closed(client):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect("/mcp", headers={"host": FAKE, **HEADERS}):
            pass
    assert closed.value.code == 1008


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (f'{{"jsonrpc": "2.0", "id": "{FAKE}'.encode(), -32700),
        (json.dumps({"jsonrpc": "2.0", "id": 1, "method": {FAKE: FAKE}}).encode(), -32602),
        (json.dumps([FAKE]).encode(), -32600),
    ],
)
def test_a_bad_body_gets_a_fixed_error(client, logs, body, code):
    response = _post(client, body)
    assert response.status_code == 400
    assert response.content == ErrorBodyGuard.fixed_body(code)
    assert response.headers["content-length"] == str(len(response.content))
    assert FAKE not in response.text and FAKE not in logs.text


def test_other_transport_errors_get_a_fixed_error(client, logs):
    wrong_type = _post(client, _list_tools(), **{"content-type": f"text/{FAKE}"})
    assert wrong_type.status_code == 400
    assert wrong_type.content == ErrorBodyGuard.fixed_body(-32600)
    deleted = client.delete("/mcp", headers=HEADERS)
    assert deleted.status_code >= 400 and deleted.json()["error"]["code"] in (-32600, -32603)
    assert FAKE not in logs.text


def _rpc(client: TestClient, method: str, params: dict) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 7, "method": method, "params": params}).encode()
    response = _post(client, body)
    assert response.status_code == 200
    assert response.headers["content-length"] == str(len(response.content))
    return response.json()


@pytest.mark.parametrize(
    ("name", "arguments", "label"),
    [
        ("echo", {"text": {FAKE: FAKE}}, "bad_arguments: "),
        ("echo", {}, "bad_arguments: "),
        (FAKE, {}, "unknown_tool: "),
    ],
)
def test_tool_call_errors_on_http_200_are_fixed(client, logs, name, arguments, label):
    answer = _rpc(client, "tools/call", {"name": name, "arguments": arguments})
    text = answer["result"]["content"][0]["text"]
    assert answer["result"]["isError"] is True and text.startswith(label)
    assert FAKE not in json.dumps(answer) and FAKE not in logs.text


def test_structured_refusals_are_kept(client):
    answer = _rpc(client, "tools/call", {"name": "refuse", "arguments": {"task": "x"}})
    assert "bad_task: task is your task id" in answer["result"]["content"][0]["text"]


@pytest.mark.parametrize(
    ("method", "params", "code"),
    [
        (FAKE, {}, -32601),
        ("tools/call", {"name": {FAKE: 1}}, -32602),
        ("resources/read", {"uri": f"file:///{FAKE}"}, -32602),
        ("prompts/get", {"name": FAKE}, -32603),
    ],
)
def test_json_rpc_errors_on_http_200_are_fixed(client, logs, method, params, code):
    answer = _rpc(client, method, params)
    assert answer == {"jsonrpc": "2.0", "id": 7, "error": ErrorBodyGuard.fixed_error(code)}
    assert FAKE not in logs.text


def test_a_large_result_passes_whole(client):
    text = "y" * 200_000
    answer = _rpc(client, "tools/call", {"name": "echo", "arguments": {"text": text}})
    assert json.loads(answer["result"]["content"][0]["text"]) == {"text": text}
