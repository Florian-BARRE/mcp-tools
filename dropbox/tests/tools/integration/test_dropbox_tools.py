# ====== Code Summary ======
# The Dropbox tools through the real app in-process (common's HTTP app, bearer key, MCP endpoint)
# over the real Dropbox SDK and a fake Dropbox: exactly the four tools, a download into the task's
# folder, bounds applied, refusals shown as their category only, and nothing given by the client or
# returned by Dropbox in the log.

# ====== Standard Library Imports ======
import json
from pathlib import Path
from urllib.parse import parse_qs

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.tools.dropbox_tools import MAX_SEARCH_RESULTS
from support.builders import RawSettings
from support.clients import McpTestClient
from support.fakes import ACCESS_TOKEN, LogCapture

QUOTE = "/Clients/ACME/quote.pdf"
SENTINEL = "SENTINEL-path-4e1"


@pytest.fixture
def client(tmp_path: Path):
    with McpTestClient(RawSettings(tmp_path).build()) as test_client:
        yield test_client


def test_exactly_the_four_tools(client):
    assert client.tool_names() == {"search", "list_folder", "get_metadata", "download"}


def test_a_download_lands_in_the_task_folder_with_read_scopes_only(client, tmp_path: Path):
    answer = client.answer("download", {"task": "t1", "path": QUOTE, "dest": "ACME/quote.pdf"})
    local = tmp_path / "drop" / "t1" / "ACME" / "quote.pdf"
    assert answer["status"] == "saved" and answer["local_path"] == str(local)
    assert answer["relative_path"] == "ACME/quote.pdf" and answer["size"] == 15
    assert answer["dropbox"]["path"] == QUOTE
    assert local.read_bytes() == b"%PDF quote ACME"
    refresh = [r for r in client.http.requests if r.url.endswith("/oauth2/token")]
    assert refresh and parse_qs(refresh[0].body)["scope"] == [
        "account_info.read files.metadata.read files.content.read"
    ]
    routes = {r.url.split("/2/", 1)[1] for r in client.http.requests if "/2/" in r.url}
    assert routes <= {"files/get_metadata", "files/download"}
    assert all(r.headers["Authorization"] == f"Bearer {ACCESS_TOKEN}"
               for r in client.http.requests if "/2/" in r.url)  # fmt: skip


def test_a_second_download_is_already_saved_without_downloading(client):
    client.answer("download", {"task": "t1", "path": QUOTE})
    client.http.requests.clear()
    assert client.answer("download", {"task": "t1", "path": QUOTE})["status"] == "already_saved"
    assert not any(r.url.endswith("/files/download") for r in client.http.requests)


def test_task_is_mandatory_and_checked_before_dropbox(client):
    assert client.call("download", {"path": QUOTE})["isError"] is True
    assert client.refusal("download", {"task": "../x", "path": QUOTE}).startswith("bad_task: ")
    bad_dest = client.refusal("download", {"task": "t1", "path": QUOTE, "dest": "../x"})
    assert bad_dest.startswith("bad_path: a file path is relative to your task folder")
    assert client.http.requests == []


def test_the_read_tools_keep_their_contract(client):
    found = client.answer("search", {"query": "quote"})
    assert found["path"] == "/" and [e["path"] for e in found["entries"]] == [QUOTE]
    listed = client.answer("list_folder", {"path": "/Clients/ACME", "limit": 1})
    assert len(listed["entries"]) == 1 and listed["cursor"].startswith("c1.")
    rest = client.answer("list_folder", {"cursor": listed["cursor"]})
    assert len(rest["entries"]) == 1 and rest["cursor"] is None
    top = client.answer("list_folder", {})
    assert [e["path"] for e in top["entries"]] == ["/Clients"]
    meta = client.answer("get_metadata", {"path": QUOTE})
    assert meta["kind"] == "file" and meta["size"] == 15 and meta["content_hash"]


def test_search_results_are_bounded(client):
    assert len(client.answer("search", {"query": "c", "max_results": 10_000})["entries"]) <= (
        MAX_SEARCH_RESULTS
    )
    body = json.loads(client.http.requests[-1].body)
    assert body["options"]["max_results"] == MAX_SEARCH_RESULTS


@pytest.mark.parametrize(
    ("tool", "arguments", "category"),
    [
        ("get_metadata", {"path": "/Private/photo.jpg"}, "outside_allowed_roots: "),
        ("get_metadata", {"path": "/Clients/none.pdf"}, "not_found: nothing at this Dropbox path"),
        ("get_metadata", {"path": "id:abc"}, "bad_path: a Dropbox path starts with '/'"),
        ("list_folder", {"cursor": "forged"}, "bad_cursor: "),
        ("search", {"query": "x" * 1001}, "bad_query: "),
        ("download", {"task": "t1", "path": "/Clients"}, "not_a_file: "),
    ],
)
def test_refusals_are_public_sentences(client, tool, arguments, category):
    assert client.refusal(tool, arguments).startswith(category)


def test_paths_given_by_the_client_and_dropbox_texts_never_reach_the_log(client):
    with LogCapture() as log:
        client.call("search", {"query": SENTINEL, "path": f"/Clients/{SENTINEL}"})
        client.call("download", {"task": "t1", "path": f"/Clients/{SENTINEL}.pdf"})
        client.call("download", {"task": "t1", "path": QUOTE, "dest": f"{SENTINEL}/x.pdf"})
        client.call("get_metadata", {"path": QUOTE})
    assert log.lines and not log.contains(SENTINEL)
    assert not log.contains("ACME") and not log.contains("quote")


def test_the_top_lists_every_allowed_folder_whatever_the_limit(tmp_path: Path):
    raw = RawSettings(tmp_path).build(ALLOWED_ROOTS="/Clients,/Private")
    with McpTestClient(raw) as test_client:
        top = test_client.answer("list_folder", {"limit": 1})
    assert [e["path"] for e in top["entries"]] == ["/Clients", "/Private"]
    assert top["cursor"] is None
