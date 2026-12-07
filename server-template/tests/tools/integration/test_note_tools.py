# ====== Code Summary ======
# The note tools through the real app in-process (common's HTTP app, bearer key, MCP endpoint): a
# call writes into the task's folder; a refusal reaches the client as its category only.

# ====== Standard Library Imports ======
import json
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import HttpAppBuilder
from server_template.entrypoint import ServerTemplateProgram
from starlette.testclient import TestClient
from support.builders import KEY, RawSettings

HEADERS = {
    "accept": "application/json, text/event-stream",
    "content-type": "application/json",
    "authorization": f"Bearer {KEY}",
}


@pytest.fixture
def client(tmp_path: Path):
    program = ServerTemplateProgram(RawSettings(tmp_path).build())
    program.load_settings()
    app = HttpAppBuilder(program.name, "0.0.0").build(
        program.server_settings(), program.tool_sets()
    )
    with TestClient(app, base_url="http://127.0.0.1:8100") as test_client:
        yield test_client


def _call(client, name: str, arguments: dict) -> dict:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    response = client.post("/mcp", json=body, headers=HEADERS)
    assert response.status_code == 200
    return response.json()["result"]


def test_write_then_read_a_note(client, tmp_path: Path):
    result = _call(client, "write_note", {"task": "t1", "name": "a.txt", "text": "hello"})
    assert result["isError"] is False
    answer = json.loads(result["content"][0]["text"])
    assert answer["relative_path"] == "notes/a.txt"
    assert (tmp_path / "drop" / "t1" / "notes" / "a.txt").read_text(encoding="utf-8") == "hello"
    (tmp_path / "outbox" / "t1").mkdir()
    (tmp_path / "outbox" / "t1" / "b.txt").write_text("handed", encoding="utf-8")
    result = _call(client, "read_note", {"task": "t1", "path": "b.txt"})
    assert json.loads(result["content"][0]["text"]) == {"path": "b.txt", "text": "handed"}


def test_task_is_mandatory_and_checked(client):
    missing = _call(client, "write_note", {"name": "a.txt", "text": "x"})
    assert missing["isError"] is True
    refused = _call(client, "write_note", {"task": "../x", "name": "a.txt", "text": "x"})
    assert refused["isError"] is True and "bad_task: " in refused["content"][0]["text"]
