# ====== Code Summary ======
# ErrorBodyGuard on a raw ASGI app, message by message: a batch request is refused before the app
# sees it, a whole answer is parsed (a value that looks like a key changes nothing), a chunked
# answer is rebuilt, an oversized one becomes a fixed error, an isError tool result keeps only
# structured refusals.

# ====== Standard Library Imports ======
import asyncio
import json
from typing import Any

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal
from mcp_server_base.http_app import ErrorBodyGuard

FAKE = "fake-value-zq81"


class FakeApp:
    """An ASGI app that answers `chunks` and records whether it was called."""

    def __init__(self, status: int, chunks: list[bytes], content_type: bytes = b"application/json"):
        self.status, self.chunks, self.content_type = status, chunks, content_type
        self.called = False

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        self.called = True
        await receive()
        await send({"type": "http.response.start", "status": self.status,
                    "headers": [(b"content-type", self.content_type)]})  # fmt: skip
        for index, chunk in enumerate(self.chunks):
            await send({"type": "http.response.body", "body": chunk,
                        "more_body": index < len(self.chunks) - 1})  # fmt: skip


def _run(app: FakeApp, request: bytes = b"{}", max_body: int = 1_000_000) -> tuple[int, bytes]:
    sent: list[dict] = []
    pending = [{"type": "http.request", "body": request[:3], "more_body": True},
               {"type": "http.request", "body": request[3:], "more_body": False}]  # fmt: skip

    async def send(message: dict) -> None:
        sent.append(message)

    async def receive() -> dict:
        return pending.pop(0) if pending else {"type": "http.disconnect"}

    asyncio.run(ErrorBodyGuard(app, max_body)({"type": "http"}, receive, send))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    return status, b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")


def _message(**members: object) -> bytes:
    return json.dumps({"jsonrpc": "2.0", "id": 1, **members}).encode()


def test_a_batch_request_is_refused_before_the_app():
    app = FakeApp(200, [_message(result={})])
    status, body = _run(app, request=b'  \n [{"jsonrpc": "2.0", "id": 1, "method": "x"}]')
    assert (status, body) == (400, ErrorBodyGuard.fixed_body(-32600)) and app.called is False


def test_a_value_that_looks_like_a_key_changes_nothing():
    result = _message(result={"content": [{"type": "text", "text": '"error": {"code": 1}'}]})
    assert _run(FakeApp(200, [result])) == (200, result)
    error = _message(error={"code": -32602, "message": f'"result": {FAKE}', "data": FAKE})
    _, body = _run(FakeApp(200, [error]))
    assert json.loads(body) == {
        "jsonrpc": "2.0",
        "id": 1,
        "error": ErrorBodyGuard.fixed_error(-32602),
    }


def test_a_chunked_answer_is_rebuilt_whole():
    result = _message(result={"x": "z" * 100_000})
    chunks = [result[i : i + 7000] for i in range(0, len(result), 7000)]
    assert _run(FakeApp(200, chunks)) == (200, result)
    error = _message(error={"code": -32601, "message": FAKE})
    _, body = _run(FakeApp(200, [error[:10], error[10:30], error[30:]]))
    assert FAKE not in body.decode() and json.loads(body)["error"]["code"] == -32601


@pytest.mark.parametrize("status", [200, 400])
def test_an_oversized_answer_becomes_a_fixed_error(status: int):
    big = _message(result={"x": FAKE * 100})
    _, body = _run(FakeApp(status, [big[:50], big[50:]]), max_body=len(big) - 1)
    assert body == ErrorBodyGuard.fixed_body(-32603)
    _, body = _run(FakeApp(status, [big]), max_body=len(big) - 1)  # one chunk alone too big
    assert body == ErrorBodyGuard.fixed_body(-32603)


def test_tool_errors_keep_only_structured_refusals():
    refusal = "Error executing tool echo: " + Refusal(CommonCategory.BAD_TASK).public_text()
    internal = Refusal(CommonCategory.INTERNAL_ERROR).public_text()
    content = [
        {"type": "text", "text": refusal},
        {"type": "text", "text": f"{internal} (ref 0a1b)"},
        {"type": "text", "text": f"Error executing tool echo: {FAKE}"},
    ]
    _, body = _run(FakeApp(200, [_message(result={"content": content, "isError": True})]))
    texts = [item["text"] for item in json.loads(body)["result"]["content"]]
    assert texts == [refusal, f"{internal} (ref 0a1b)", internal]


def test_non_json_and_unparsable_answers():
    assert _run(FakeApp(200, [FAKE.encode()], b"text/plain")) == (200, FAKE.encode())
    assert _run(FakeApp(200, [FAKE.encode()])) == (200, ErrorBodyGuard.fixed_body(-32603))
    assert _run(FakeApp(200, [b"[1]"])) == (200, ErrorBodyGuard.fixed_body(-32603))


def _run_events(app: FakeApp, events: list[dict], **caps: int) -> tuple[int, bytes, int]:
    """Run the guard on raw request events; returns status, body and the events left unread."""
    sent: list[dict] = []
    pending = list(events)

    async def send(message: dict) -> None:
        sent.append(message)

    async def receive() -> dict:
        return pending.pop(0) if pending else {"type": "http.disconnect"}

    asyncio.run(ErrorBodyGuard(app, **caps)({"type": "http"}, receive, send))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, body, len(pending)


def test_a_fragmented_blank_prefix_past_the_byte_limit_is_refused():
    events = [{"type": "http.request", "body": b" " * 100, "more_body": True} for _ in range(20)]
    events.append({"type": "http.request", "body": b"{}", "more_body": False})
    app = FakeApp(200, [_message(result={})])
    status, body, left = _run_events(app, events, max_peek_bytes=1000)
    assert (status, body) == (413, ErrorBodyGuard.fixed_body(-32600))
    assert app.called is False and left == 10  # stopped at the event past the bound


def test_empty_events_past_the_event_limit_are_refused():
    events = [{"type": "http.request", "body": b"", "more_body": True} for _ in range(50)]
    app = FakeApp(200, [_message(result={})])
    status, body, left = _run_events(app, events, max_peek_events=8)
    assert (status, body) == (413, ErrorBodyGuard.fixed_body(-32600))
    assert app.called is False and left == 41


def test_a_blank_prefix_within_the_limits_reaches_the_app():
    events = [{"type": "http.request", "body": b"", "more_body": True} for _ in range(3)]
    events.append({"type": "http.request", "body": b"  {}", "more_body": False})
    app = FakeApp(200, [_message(result={})])
    status, _, _ = _run_events(app, events, max_peek_events=8, max_peek_bytes=1000)
    assert status == 200 and app.called is True


def test_a_valid_refusal_loses_any_other_field():
    refusal = Refusal(CommonCategory.BAD_TASK).public_text()
    item = {"type": "text", "text": refusal, "_meta": {"x": FAKE}, "annotations": {"y": FAKE}}
    _, body = _run(FakeApp(200, [_message(result={"content": [item], "isError": True})]))
    assert json.loads(body)["result"]["content"] == [{"type": "text", "text": refusal}]
    assert FAKE not in body.decode()
