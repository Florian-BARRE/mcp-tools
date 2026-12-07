# ====== Code Summary ======
# The tools through the real app in-process (common's HTTP app, bearer key, MCP endpoint) on the
# sample mailbox: the thirteen tools are listed (no send, delete, expunge, flag or mark tool);
# reading pages and flags, sorting, save_attachments then create_draft with what it wrote; every
# answer carrying mail text has the untrusted notice; refusals reach the client as their category
# only; an unexpected failure leaks nothing.

# ====== Standard Library Imports ======
import json
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.entrypoint import ImapMailProgram
from support.sample import SAMPLE_TEXT, SampleMailbox
from mcp_server_base import HttpAppBuilder
from starlette.testclient import TestClient
from support.builders import KEY, PASSWORD, RawSettings

HEADERS = {
    "accept": "application/json, text/event-stream",
    "content-type": "application/json",
    "authorization": f"Bearer {KEY}",
}
FOLDER = "2026-11-20 - Sample report - uid1"


@pytest.fixture
def mailbox() -> SampleMailbox:
    return SampleMailbox.with_sample()


@pytest.fixture
def client(tmp_path: Path, mailbox: SampleMailbox):
    program = ImapMailProgram(RawSettings(tmp_path).build(), lambda _: mailbox)
    program.load_settings()
    app = HttpAppBuilder(program.name, "0.0.0").build(
        program.server_settings(), program.tool_sets()
    )
    with TestClient(app, base_url="http://127.0.0.1:8100") as test_client:
        yield test_client


def _rpc(client, method: str, params: dict) -> dict:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    response = client.post("/mcp", json=body, headers=HEADERS)
    assert response.status_code == 200
    return response.json()["result"]


def _call(client, name: str, arguments: dict) -> dict:
    return _rpc(client, "tools/call", {"name": name, "arguments": arguments})


def _answer(result: dict) -> dict:
    assert result["isError"] is False, result
    return json.loads(result["content"][0]["text"])


def test_only_the_thirteen_tools_are_served(client):
    tools = {tool["name"]: tool for tool in _rpc(client, "tools/list", {})["tools"]}
    assert set(tools) == {
        "list_folders",
        "folder_status",
        "list_messages",
        "list_headers",
        "search_messages",
        "get_message",
        "list_flagged",
        "move_messages",
        "create_folder",
        "rename_folder",
        "list_attachments",
        "save_attachments",
        "create_draft",
    }
    for name in ["list_messages", "search_messages", "get_message", "list_attachments"]:
        assert "untrusted" in tools[name]["description"], name
    for name, tool in tools.items():
        annotations = tool.get("annotations") or {}
        assert annotations.get("destructiveHint") is not True, name
    assert set(tools["save_attachments"]["inputSchema"]["required"]) >= {"task", "folder", "uid"}
    assert "task" in tools["create_draft"]["inputSchema"]["required"]
    assert "does NOT send" in tools["create_draft"]["description"]


def test_save_then_draft_from_the_drop_and_the_outbox(client, tmp_path: Path, mailbox):
    listed = _answer(_call(client, "list_attachments", {"folder": "INBOX", "uid": "1"}))
    assert [a["filename"] for a in listed["attachments"]] == ["notes.txt"]
    saved = _answer(
        _call(client, "save_attachments", {"task": "t1", "folder": "INBOX", "uid": "1"})
    )
    (file,) = saved["files"]
    assert file["status"] == "saved" and file["draft_path"] == f"drop/{FOLDER}/notes.txt"
    written = tmp_path / "drop" / "t1" / FOLDER / "notes.txt"
    assert written.read_text(encoding="utf-8") == SAMPLE_TEXT
    (tmp_path / "outbox" / "t1").mkdir()
    (tmp_path / "outbox" / "t1" / "plan.pdf").write_bytes(b"%PDF-1.7 plan")
    draft = _answer(
        _call(
            client,
            "create_draft",
            {
                "task": "t1",
                "to": ["Sandy <sandy@example.com>"],
                "subject": "Re: Sample report",
                "body": "Voici.",
                "attachments": [file["draft_path"], "outbox/plan.pdf"],
                "reply_to_uid": "1",
            },
        )
    )
    assert draft["saved"] is True and draft["folder"] == "Drafts"
    assert [a["filename"] for a in draft["attachments"]] == ["notes.txt", "plan.pdf"]
    assert mailbox.folders["Drafts"].messages[draft["draft_uid"]].draft is True
    assert list(mailbox.folders["INBOX"].messages) == ["1"]
    assert draft["subject"] == "Re: Sample report" and draft["quoted"] is True


def test_a_draft_answer_naming_a_message_by_its_subject_is_untrusted(client, mailbox):
    raw = _call(
        client,
        "create_draft",
        {
            "task": "t1",
            "to": ["Sandy <sandy@example.com>"],
            "subject": "Pour info",
            "body": "Ci-joint.",
            "attach_messages": [{"folder": "INBOX", "uid": "1"}],
        },
    )
    draft = _answer(raw)
    assert draft["attached_messages"][0]["filename"] == "Sample report.eml"
    assert list(draft)[0] == "untrusted" and "folder names" in draft["untrusted"]


def test_reading_shows_flags_pages_and_marks_the_answer_untrusted(client, mailbox):
    folders = _answer(_call(client, "list_folders", {"with_counts": True}))
    assert folders["untrusted"]
    by_name = {entry["name"]: entry for entry in folders["folders"]}
    assert by_name["Drafts"]["special"] == "drafts" and by_name["INBOX"]["messages"] == 1
    status = _answer(_call(client, "folder_status", {"folder": "INBOX"}))
    assert (status["messages"], status["unseen"], status["uidnext"]) == (1, 1, 2)
    listed = _answer(_call(client, "list_messages", {"folder": "INBOX"}))
    (row,) = listed["messages"]
    assert (row["uid"], row["flagged"], row["seen"]) == ("1", True, False)
    assert listed["untrusted"] and listed["total"] == 1
    headers = _answer(_call(client, "list_headers", {"extra_headers": ["Message-ID"]}))
    assert headers["messages"][0]["headers"] == {"Message-ID": ["<sample-1@example.com>"]}
    found = _answer(_call(client, "search_messages", {"subject": "report", "flagged": True}))
    assert found["total"] == 1
    message = _answer(_call(client, "get_message", {"folder": "INBOX", "uid": "1"}))
    assert message["body"]["text"].startswith("Hello,") and message["attachment_count"] == 1
    assert message["untrusted"] and message["seen"] is False
    assert mailbox.folders["INBOX"].messages["1"].seen is False


def test_sorting_moves_and_creates(client, mailbox):
    created = _answer(_call(client, "create_folder", {"name": "Clients/Acme"}))
    assert created["created"] is True and "Clients/Acme" in mailbox.folders
    moved = _answer(
        _call(
            client,
            "move_messages",
            {"folder": "INBOX", "uids": ["1"], "to_folder": "Clients/Acme"},
        )
    )
    assert moved["uid_map"] == {"1": "1"} and mailbox.folders["INBOX"].messages == {}


def test_flagged_and_rename(client, mailbox):
    flagged = _answer(_call(client, "list_flagged", {}))
    assert flagged["total"] == 1 and flagged["folders"][0]["messages"][0]["uid"] == "1"
    renamed = _answer(_call(client, "rename_folder", {"folder": "Archive", "new_name": "Old"}))
    assert renamed["renamed"] is True and "Old" in mailbox.folders


@pytest.mark.parametrize(
    ("name", "arguments", "label"),
    [
        ("save_attachments", {"task": "../x", "folder": "INBOX", "uid": "1"}, "bad_task: "),
        ("list_attachments", {"folder": "INBOX", "uid": "1; DROP"}, "bad_uid: "),
        ("list_attachments", {"folder": "Nope", "uid": "1"}, "folder_not_found: "),
        (
            "create_draft",
            {
                "task": "t1",
                "to": ["a@example.com"],
                "subject": "s",
                "body": "b",
                "attachments": ["/etc/passwd"],
            },
            "bad_area: ",
        ),  # fmt: skip
        ("rename_folder", {"folder": "INBOX", "new_name": "X"}, "special_folder: "),
        ("search_messages", {"folder": "INBOX"}, "no_criterion: "),
        ("list_messages", {"limit": 101}, "bad_limit: "),
        (
            "move_messages",
            {"folder": "INBOX", "uids": ["1"], "to_folder": "Nope"},
            "folder_not_found: ",
        ),
        ("get_message", {"folder": "INBOX", "uid": "1", "max_body_chars": 0}, "bad_body_size: "),
        (
            "create_draft",
            {
                "task": "t1",
                "to": ["a@example.com"],
                "subject": "s",
                "body": "b",
                "html_body": '<img src="https://tracker.example/p.gif">',
            },
            "html_refused: ",
        ),  # fmt: skip
    ],
)
def test_refusals_reach_the_agent_as_their_category(client, name, arguments, label):
    result = _call(client, name, arguments)
    assert result["isError"] is True
    text = result["content"][0]["text"]
    assert label in text
    assert "/etc" not in text and "DROP" not in text


def test_task_is_mandatory(client):
    result = _call(client, "save_attachments", {"folder": "INBOX", "uid": "1"})
    assert result["isError"] is True


def test_an_unexpected_failure_leaks_nothing(tmp_path: Path):
    class Broken(SampleMailbox):
        def open(self):
            raise RuntimeError(f"password={PASSWORD} host=imap.internal")

    program = ImapMailProgram(RawSettings(tmp_path).build(), lambda _: Broken({}))
    program.load_settings()
    app = HttpAppBuilder(program.name, "0.0.0").build(
        program.server_settings(), program.tool_sets()
    )
    with TestClient(app, base_url="http://127.0.0.1:8100") as test_client:
        result = _call(test_client, "list_flagged", {})
    text = result["content"][0]["text"]
    assert result["isError"] is True and "internal_error: " in text
    assert PASSWORD not in text and "imap.internal" not in text
