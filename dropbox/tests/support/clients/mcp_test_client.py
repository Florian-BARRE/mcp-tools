# ====== Code Summary ======
# McpTestClient: the real HTTP app of dropbox (common's app, bearer key, MCP endpoint) built
# from a raw environment and served in-process, with its Dropbox client going to FakeDropboxHttp.
# It sends JSON-RPC requests as an MCP client would and returns their answers.

# ====== Standard Library Imports ======
from __future__ import annotations

import json
from types import TracebackType
from typing import Any

# ====== Third-Party Library Imports ======
from dropbox_server.entrypoint import DropboxProgram
from mcp_server_base import HttpAppBuilder
from starlette.testclient import TestClient

# ====== Internal Project Imports ======
from ..builders import KEY
from ..fakes import FakeDropboxHttp

BASE_URL = "http://127.0.0.1:8100"


class McpTestClient:
    """The app over a fake Dropbox, as a context manager.

    Args:
        raw (dict[str, str]): The raw settings.
        http (FakeDropboxHttp | None): The fake Dropbox (a fresh one when None).
    """

    def __init__(self, raw: dict[str, str], http: FakeDropboxHttp | None = None) -> None:
        self.http = http or FakeDropboxHttp()
        self.program = DropboxProgram(raw, session=self.http.session())
        self.program.load_settings()
        app = HttpAppBuilder(self.program.name, "0.0.0").build(
            self.program.server_settings(), self.program.tool_sets()
        )
        self._client = TestClient(app, base_url=BASE_URL)

    def __enter__(self) -> McpTestClient:
        self._client.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._client.__exit__(exc_type, exc, traceback)

    # =======================
    #   Public Methods
    # =======================
    def post(self, body: dict[str, Any], key: str = KEY) -> Any:
        """POST a JSON-RPC body to /mcp; the raw HTTP response."""
        headers = {
            "accept": "application/json, text/event-stream",
            "content-type": "application/json",
            "authorization": f"Bearer {key}",
        }
        return self._client.post("/mcp", json=body, headers=headers)

    def get(self, path: str) -> Any:
        """GET a path; the raw HTTP response."""
        return self._client.get(path)

    def tool_names(self) -> set[str]:
        """The names tools/list answers."""
        answer = self.post({"jsonrpc": "2.0", "id": 0, "method": "tools/list"}).json()
        return {tool["name"] for tool in answer["result"]["tools"]}

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """The `result` of a tools/call (isError and content)."""
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        response = self.post(body)
        assert response.status_code == 200
        return response.json()["result"]

    def answer(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """The decoded answer of a call that must succeed."""
        result = self.call(name, arguments)
        assert result["isError"] is False, result["content"][0]["text"]
        return json.loads(result["content"][0]["text"])

    def refusal(self, name: str, arguments: dict[str, Any]) -> str:
        """The public sentence of a call that must be refused (without the SDK's prefix)."""
        result = self.call(name, arguments)
        assert result["isError"] is True
        return result["content"][0]["text"].removeprefix(f"Error executing tool {name}: ")
