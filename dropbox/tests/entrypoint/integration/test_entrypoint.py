# ====== Code Summary ======
# The command line of dropbox end to end in-process, over the real Dropbox SDK and a fake
# Dropbox: the startup check passes, defers or stops by a public category (never a value, a remote
# text or a traceback), a broken environment is refused before Dropbox is asked, the purge cleans
# the drop root, --version answers.

# ====== Standard Library Imports ======
import json
import os
import time
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.entrypoint import DropboxProgram, main
from mcp_server_base import ServerCli
from support.builders import RawSettings
from support.fakes import FakeAccount, FakeDropboxHttp, FakeRunner, LogCapture

SENTINEL = "SENTINEL-e2e-91c"
FOLDER = FakeAccount().wire("/Clients")


def run(
    raw: dict[str, str], command: str, http: FakeDropboxHttp
) -> tuple[int, FakeRunner, LogCapture]:
    runner = FakeRunner()
    program = DropboxProgram(raw, session=http.session())
    with LogCapture() as log:
        code = ServerCli(program, runner=runner).run([command])
    assert not log.contains(SENTINEL) and not log.contains("Traceback")
    assert not log.contains("Test Account") and not log.contains("test@example.com")
    return code, runner, log


@pytest.mark.parametrize("command", ["check", "serve"])
def test_check_and_serve_pass_when_dropbox_accepts(tmp_path: Path, command: str):
    code, runner, log = run(RawSettings(tmp_path).build(), command, FakeDropboxHttp())
    assert code == 0 and log.contains("Dropbox authorization accepted (folders=1)")
    assert runner.served == ([("127.0.0.1", 8100)] if command == "serve" else [])


@pytest.mark.parametrize("command", ["check", "serve"])
def test_a_broken_environment_is_refused_before_dropbox_is_asked(tmp_path: Path, command: str):
    http = FakeDropboxHttp()
    raw = RawSettings(tmp_path).build(
        MAX_FILE_MB=f"5{SENTINEL}", DROP_ROOT=str(tmp_path / SENTINEL)
    )
    code, runner, log = run(raw, command, http)
    assert code == 1 and not runner.served and http.requests == []
    assert log.contains("DROPBOX_MAX_FILE_MB must be a positive whole number")
    assert log.contains("DROPBOX_DROP_ROOT is not a writable folder")


@pytest.mark.parametrize(
    "body", [f"not json {SENTINEL}".encode(), json.dumps({"note": SENTINEL}).encode()]
)
def test_a_malformed_refresh_defers_serve_and_fails_nothing_else(tmp_path: Path, body: bytes):
    http = FakeDropboxHttp()
    http.refresh_answer = (200, body)
    code, runner, log = run(RawSettings(tmp_path).build(), "serve", http)
    assert (
        code == 0 and runner.served and log.contains("startup check deferred: dropbox_unavailable")
    )


@pytest.mark.parametrize("command", ["check", "serve"])
def test_a_refused_refresh_stops_by_its_category(tmp_path: Path, command: str):
    http = FakeDropboxHttp()
    http.refresh_answer = (400, json.dumps({"error": "invalid_grant", "d": SENTINEL}).encode())
    code, runner, log = run(RawSettings(tmp_path).build(), command, http)
    assert code == 1 and not runner.served and log.contains("dropbox_auth_refused")


# Folder answers the startup check must refuse: each is the complete folder with one field broken.
BROKEN_FOLDERS = [
    {**FOLDER, "path_lower": "x"},
    {**FOLDER, "path_lower": "/clients/"},
    {**FOLDER, "path_lower": "/a/../clients"},
    {**FOLDER, "path_lower": "/a//clients"},
    {**FOLDER, "path_lower": "/a/./clients"},
    {**FOLDER, "path_lower": "/"},
    {**FOLDER, "path_lower": "/a\u0001b"},
    {**FOLDER, "path_lower": 7},
    {key: value for key, value in FOLDER.items() if key != "path_lower"},
    {**FOLDER, "path_display": ""},
    {key: value for key, value in FOLDER.items() if key != "path_display"},
    {**FOLDER, "id": ""},
    {**FOLDER, "id": 7},
    {key: value for key, value in FOLDER.items() if key != "id"},
    {key: value for key, value in FOLDER.items() if key != "name"},
    {**FOLDER, "sharing_info": 7},
    {**FOLDER, "property_groups": SENTINEL},
    {**FOLDER, ".tag": "file"},
    [FOLDER],
]


@pytest.mark.parametrize("answer", BROKEN_FOLDERS)
def test_check_refuses_a_folder_answer_it_cannot_use(tmp_path: Path, answer):
    http = FakeDropboxHttp()
    http.lookup_answer = answer
    code, _, log = run(RawSettings(tmp_path).build(), "check", http)
    assert code == 1 and not log.contains("authorization accepted")
    assert (http.requests[-1].url or "").endswith("/2/files/get_metadata")


def test_the_whole_account_needs_no_folder_lookup(tmp_path: Path):
    http = FakeDropboxHttp()
    code, _, log = run(RawSettings(tmp_path).build(ALLOWED_ROOTS=""), "check", http)
    assert code == 0 and log.contains("folders=all")
    assert not any((r.url or "").endswith("/files/get_metadata") for r in http.requests)


def test_purge_cleans_the_drop_root(tmp_path: Path):
    raw = RawSettings(tmp_path)
    old = time.time() - 40 * 86_400
    stale = raw.drop_root / "stale_task"
    stale.mkdir()
    (stale / "a.pdf").write_bytes(b"x")
    os.utime(stale / "a.pdf", (old, old))
    os.utime(stale, (old, old))
    (raw.drop_root / "fresh_task").mkdir()
    http = FakeDropboxHttp()
    program = DropboxProgram(raw.build(), session=http.session())
    assert ServerCli(program).run(["purge", "--days", "30"]) == 0
    assert not stale.exists() and (raw.drop_root / "fresh_task").exists()
    assert http.requests == []


def test_version(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out.startswith("dropbox 0.1.0")
