# ====== Code Summary ======
# SmokeCalls: the real tool calls of an image smoke test, read from
# `<server>/docker/smoke_calls.json` (optional): files to put in the outbox, tool calls with a text
# their result must contain, and files the server must have written into the drop folder. Without
# the file, only the generic checks run.
#
# Every path is `<task>/<relative path>`: a task id, then plain names (letters, digits, '_', '-',
# '.', never first a '.'), no '..', no absolute path, no backslash; the whole file is checked before
# anything is created, run or read. Format:
#   {"outbox_files": {"<task>/<path>": "<text>"},
#    "calls": [{"tool": "<name>", "arguments": {...}, "result_contains": "<text>"}],
#    "drop_files": {"<task>/<path>": "<text>"}}

# ====== Standard Library Imports ======
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

# ====== Constants ======
CALLS_FILE: Final[str] = "docker/smoke_calls.json"
HTTP_TIMEOUT_SECONDS: Final[float] = 5.0
STALE_TASK: Final[str] = "smoke_stale"
_TASK_ID: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9_-]{1,64}")
_PART: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
_MAX_PARTS: Final[int] = 8
_KEYS: Final[frozenset[str]] = frozenset({"outbox_files", "calls", "drop_files"})
_CALL_KEYS: Final[frozenset[str]] = frozenset({"tool", "arguments", "result_contains"})


@dataclass
class SmokeCalls:
    """The real calls of one server's smoke test."""

    outbox_files: dict[str, str] = field(default_factory=dict)
    calls: list[dict[str, Any]] = field(default_factory=list)
    drop_files: dict[str, str] = field(default_factory=dict)

    @staticmethod
    def check_path(path: object) -> str:
        """`path` when it is `<task>/<names>` inside its task, else ValueError."""
        if not isinstance(path, str):
            raise ValueError(f"{CALLS_FILE}: a file path is a string")
        parts = path.split("/")
        if not (
            2 <= len(parts) <= _MAX_PARTS
            and _TASK_ID.fullmatch(parts[0])
            and parts[0] != STALE_TASK
            and all(_PART.fullmatch(part) and part not in (".", "..") for part in parts[1:])
        ):
            raise ValueError(f"{CALLS_FILE}: a file path is <task>/<names> inside its task")
        return path

    @classmethod
    def _files(cls, raw: object) -> dict[str, str]:
        """A checked `{path: text}` map."""
        if not isinstance(raw, dict):
            raise ValueError(f"{CALLS_FILE}: files are a map of paths to texts")
        for path, text in raw.items():
            cls.check_path(path)
            if not isinstance(text, str):
                raise ValueError(f"{CALLS_FILE}: a file text is a string")
        return dict(raw)

    @staticmethod
    def _calls(raw: object) -> list[dict[str, Any]]:
        """A checked list of calls."""
        if not isinstance(raw, list):
            raise ValueError(f"{CALLS_FILE}: calls are a list")
        for call in raw:
            if not (
                isinstance(call, dict)
                and set(call) == _CALL_KEYS
                and isinstance(call["tool"], str)
                and isinstance(call["arguments"], dict)
                and isinstance(call["result_contains"], str)
            ):
                raise ValueError(f"{CALLS_FILE}: each call has tool, arguments, result_contains")
        return list(raw)

    @classmethod
    def parse(cls, raw: object) -> SmokeCalls:
        """Check the whole content of a calls file.

        Raises:
            ValueError: If anything is not of the documented shape.
        """
        if not isinstance(raw, dict) or not set(raw) <= _KEYS:
            raise ValueError(f"{CALLS_FILE}: an object with outbox_files, calls, drop_files")
        return cls(
            cls._files(raw.get("outbox_files", {})),
            cls._calls(raw.get("calls", [])),
            cls._files(raw.get("drop_files", {})),
        )

    @classmethod
    def load(cls, server_dir: Path) -> SmokeCalls:
        """The server's calls, or none when it has no calls file.

        Raises:
            ValueError: If the file is not valid JSON of the documented shape.
        """
        path = server_dir / CALLS_FILE
        if not path.is_file():
            return cls()
        return cls.parse(json.loads(path.read_text(encoding="utf-8")))

    @staticmethod
    def call(base: str, key: str, tool: str, arguments: dict[str, Any]) -> str | None:
        """The text of a tool call's result, or None when the call failed or was refused."""
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
        request = urllib.request.Request(
            f"{base}/mcp",
            data=json.dumps(body).encode(),
            headers={
                "accept": "application/json, text/event-stream",
                "content-type": "application/json",
                "authorization": f"Bearer {key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:  # noqa: S310
                result = json.loads(response.read())["result"]
        except urllib.error.URLError, OSError, ValueError, KeyError:
            return None
        if result.get("isError"):
            return None
        return "".join(item.get("text", "") for item in result.get("content", []))
