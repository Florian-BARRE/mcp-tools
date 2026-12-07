# ====== Code Summary ======
# ErrorBodyGuard: no error text of the MCP transport reaches a client. The SDK puts request values
# into error answers (a parse or validation error, an unknown method, resource or prompt name), on
# HTTP 400 and above and on HTTP 200 alike. The guard works on whole JSON messages, never on bytes:
#   - a request whose body is a JSON array (a JSON-RPC batch, not part of the MCP versions served)
#     is refused with a fixed error before it reaches the SDK, so every answer is one message; what
#     is retained to find its first byte is bounded (bytes and events, checked before storing), and
#     a request past those bounds is refused (413) without reaching the SDK either;
#   - an answer is held whole, at most `max_body` bytes (checked before each chunk is added; a
#     longer one becomes a fixed internal error), then parsed:
#       status 400 and above: a fixed JSON-RPC error (the SDK's code kept when it is a known one);
#       a top-level "error" member: the fixed message of its code, no `data`, the id kept;
#       a tool result with isError: each text kept only when it is a refusal of a RefusalCategory
#       (the structured refusals of ToolBoundary and GuardedMCPServer), else the internal_error
#       label; anything else passes unchanged.

# ====== Standard Library Imports ======
from __future__ import annotations

import json
import re
from collections.abc import Iterator, MutableMapping
from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server.transport_security import DEFAULT_MAX_REQUEST_BODY_SIZE

# ====== Internal Project Imports ======
from ..refusal import CommonCategory, Refusal, RefusalCategory

# ====== Constants ======
MAX_BODY_BYTES: Final[int] = 16 * 1024 * 1024
# What the batch check may retain of a request before its first non-blank byte: the SDK's own body
# limit in bytes, and a number of ASGI events (empty ones count too).
MAX_PEEK_BYTES: Final[int] = DEFAULT_MAX_REQUEST_BODY_SIZE
MAX_PEEK_EVENTS: Final[int] = 1024
_MESSAGES: Final[dict[int, str]] = {
    -32700: "parse error: the body is not valid JSON",
    -32600: "invalid request: one JSON-RPC message per request, no batch",
    -32601: "method not found",
    -32602: "invalid params: the message does not match the MCP schema",
    -32603: "internal error",
}
_INVALID: Final[int] = -32600
_INTERNAL: Final[int] = -32603
_BY_STATUS: Final[dict[int, int]] = {500: _INTERNAL}
_KEPT_HEADERS: Final[frozenset[bytes]] = frozenset({b"allow"})
_WHITESPACE: Final[bytes] = b" \t\r\n"
# The SDK's prefix of a tool's own error, before the refusal text.
_TOOL_PREFIX: Final[re.Pattern[str]] = re.compile(r"Error executing tool [A-Za-z0-9_.-]{1,128}: ")
_REF_SUFFIX: Final[re.Pattern[str]] = re.compile(r" \(ref [0-9a-f]{1,64}\)")


class ErrorBodyGuard:
    """Refuse batches and rewrite the error answers of the inner app.

    Args:
        app (Any): The inner ASGI app (the MCP transport).
        max_body (int): The largest answer held, in bytes.
        max_peek_bytes (int): The most request bytes retained before the first non-blank one.
        max_peek_events (int): The most request events retained before it.
    """

    _app: Any
    _max_body: int
    _max_peek_bytes: int
    _max_peek_events: int

    def __init__(
        self,
        app: Any,
        max_body: int = MAX_BODY_BYTES,
        max_peek_bytes: int = MAX_PEEK_BYTES,
        max_peek_events: int = MAX_PEEK_EVENTS,
    ) -> None:
        self._app = app
        self._max_body = max_body
        self._max_peek_bytes = max_peek_bytes
        self._max_peek_events = max_peek_events

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _categories() -> Iterator[type[RefusalCategory]]:
        """Every RefusalCategory declared in the process (servers add theirs at import)."""
        pending = list(RefusalCategory.__subclasses__())
        while pending:
            category = pending.pop()
            pending.extend(category.__subclasses__())
            yield category

    @classmethod
    def _is_refusal(cls, text: str) -> bool:
        """Whether a tool error text is a structured refusal (with or without the SDK prefix)."""
        prefix = _TOOL_PREFIX.match(text)
        public = text[prefix.end() :] if prefix else text
        internal = Refusal(CommonCategory.INTERNAL_ERROR).public_text()
        if public.startswith(internal) and _REF_SUFFIX.fullmatch(public[len(internal) :]):
            return True
        return any(
            public == f"{member.value}: {member.label}"
            for category in cls._categories()
            for member in category
        )

    @staticmethod
    def _known(code: object, fallback: int) -> int:
        """`code` when it is one of the JSON-RPC codes, else `fallback`."""
        return code if isinstance(code, int) and code in _MESSAGES else fallback

    @classmethod
    def _error_code(cls, message: object, fallback: int) -> int:
        """The known code of a JSON-RPC error message, else `fallback`."""
        error = message.get("error") if isinstance(message, dict) else None
        return cls._known(error.get("code") if isinstance(error, dict) else None, fallback)

    @classmethod
    def _fixed_tool_result(cls, message: dict[str, Any]) -> dict[str, Any] | None:
        """The message with the texts of an isError tool result fixed; None when nothing to fix."""
        result = message.get("result")
        if not (isinstance(result, dict) and result.get("isError") is True):
            return None
        content = result.get("content")
        items = content if isinstance(content, list) else []
        internal = Refusal(CommonCategory.INTERNAL_ERROR).public_text()
        # Each item is rebuilt from the fields the contract allows (type and text): a refusal keeps
        # its text, anything else gets the internal_error label; no other field passes.
        fixed = [
            {"type": "text", "text": item["text"]}
            if isinstance(item, dict)
            and isinstance(item.get("text"), str)
            and cls._is_refusal(item["text"])
            else {"type": "text", "text": internal}
            for item in items
        ] or [{"type": "text", "text": internal}]
        return {
            "jsonrpc": "2.0",
            "id": message.get("id"),
            "result": {"content": fixed, "isError": True},
        }

    @classmethod
    def _answer(cls, status: int, body: bytes) -> bytes | None:
        """The body to send instead of `body`; None to send `body` unchanged."""
        try:
            message = json.loads(body)
        except ValueError:
            message = None
        if status >= 400:
            return cls.fixed_body(cls._error_code(message, _BY_STATUS.get(status, _INVALID)))
        if not isinstance(message, dict):
            return cls.fixed_body(_INTERNAL)
        if "error" in message:
            error = cls.fixed_error(cls._error_code(message, _INTERNAL))
            return json.dumps({"jsonrpc": "2.0", "id": message.get("id"), "error": error}).encode()
        fixed = cls._fixed_tool_result(message)
        return None if fixed is None else json.dumps(fixed).encode()

    @staticmethod
    def _is_json(start: MutableMapping[str, Any]) -> bool:
        """Whether a response start announces a JSON body."""
        for key, value in start.get("headers", []):
            if key.lower() == b"content-type":
                return value.lower().startswith(b"application/json")
        return False

    @staticmethod
    async def _send_body(send: Any, start: MutableMapping[str, Any], body: bytes) -> None:
        """Send `start` (kept headers, new length) and `body` as the whole response."""
        headers = [(k, v) for k, v in start.get("headers", []) if k.lower() in _KEPT_HEADERS]
        headers += [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
        ]
        await send({"type": "http.response.start", "status": start["status"], "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def _peek(self, receive: Any) -> tuple[list[MutableMapping[str, Any]], bytes] | None:
        """Read the request until its first non-blank byte; returns the events read and it.

        None when the bounds are passed first (nothing more is retained).
        """
        read: list[MutableMapping[str, Any]] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                read.append(message)
                return read, b""
            body = bytes(message.get("body", b""))
            size += len(body)
            if len(read) >= self._max_peek_events or size > self._max_peek_bytes:
                return None
            read.append(message)
            first = body.lstrip(_WHITESPACE)[:1]
            if first or not message.get("more_body", False):
                return read, first

    # =======================
    #   Public Methods
    # =======================
    @staticmethod
    def fixed_error(code: int) -> dict[str, Any]:
        """The fixed JSON-RPC error object of `code`."""
        return {"code": code, "message": _MESSAGES[code]}

    @classmethod
    def fixed_body(cls, code: int) -> bytes:
        """The JSON-RPC error body sent for a transport error of `code`."""
        return json.dumps({"jsonrpc": "2.0", "id": None, "error": cls.fixed_error(code)}).encode()

    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        peeked = await self._peek(receive)
        if peeked is None:
            await self._send_body(send, {"status": 413}, self.fixed_body(_INVALID))
            return
        read, first = peeked
        if first == b"[":
            await self._send_body(send, {"status": 400}, self.fixed_body(_INVALID))
            return

        async def replayed_receive() -> MutableMapping[str, Any]:
            return read.pop(0) if read else await receive()

        state: dict[str, Any] = {"start": None, "held": bytearray(), "overflow": False}

        async def guarded_send(message: MutableMapping[str, Any]) -> None:
            if message["type"] == "http.response.start":
                if message["status"] >= 400 or self._is_json(message):
                    state["start"] = message
                else:
                    await send(message)
                return
            if message["type"] != "http.response.body" or state["start"] is None:
                await send(message)
                return
            chunk = bytes(message.get("body", b""))
            if state["overflow"] or len(state["held"]) + len(chunk) > self._max_body:
                state["overflow"] = True
                state["held"].clear()
            else:
                state["held"] += chunk
            if message.get("more_body", False):
                return
            start, held = state["start"], bytes(state["held"])
            if state["overflow"]:
                body: bytes | None = self.fixed_body(_INTERNAL)
            else:
                body = self._answer(start["status"], held)
            if body is None:
                await send(start)
                await send({"type": "http.response.body", "body": held})
            else:
                await self._send_body(send, start, body)

        await self._app(scope, replayed_receive, guarded_send)
