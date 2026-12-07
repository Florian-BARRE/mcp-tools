# ====== Code Summary ======
# Behaviour of DropboxSettingsBuilder: a valid environment gives typed settings; a broken one
# is refused with every problem named at once (common's and Dropbox's), never a value.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.config import DropboxSettingsBuilder
from dropbox_server.libs.root_policy import PathSyntax
from mcp_server_base import ConfigError
from support.builders import APP_SECRET, KEY, REFRESH_TOKEN, RawSettings

SENTINEL = "SENTINEL-config-91f"


def build(raw: dict[str, str]):
    return DropboxSettingsBuilder(PathSyntax.is_valid).build(raw)


def problems(raw: dict[str, str]) -> list[str]:
    with pytest.raises(ConfigError) as caught:
        build(raw)
    assert SENTINEL not in str(caught.value)
    return caught.value.problems


def test_valid_environment_and_defaults(tmp_path: Path):
    raw = RawSettings(tmp_path)
    settings = build(raw.build(ALLOWED_ROOTS="/Clients, /Projects"))
    assert settings.server.port == 8100 and settings.server.mcp_keys == (KEY,)
    assert settings.task_area.roots == (raw.drop_root,)
    assert settings.task_area.max_file_bytes == 1024 * 1024
    assert settings.dropbox.allowed_roots == ("/Clients", "/Projects")
    assert settings.dropbox.timeout_s == 60
    text = repr(settings)
    assert all(secret not in text for secret in (KEY, APP_SECRET, REFRESH_TOKEN, "fake-app-key"))
    assert build(raw.build(ALLOWED_ROOTS="")).dropbox.allowed_roots == ()


def test_secrets_may_come_from_files(tmp_path: Path):
    secret_file = tmp_path / "refresh"
    secret_file.write_text("from-a-file\n", encoding="utf-8")
    raw = RawSettings(tmp_path).build(REFRESH_TOKEN="", REFRESH_TOKEN_FILE=str(secret_file))
    assert build(raw).dropbox.refresh_token == "from-a-file"


def test_every_problem_is_named_without_its_value(tmp_path: Path):
    raw = RawSettings(tmp_path).build(
        PORT=f"80{SENTINEL}",
        REFRESH_TOKEN="",
        APP_KEY="",
        MAX_FILE_MB=SENTINEL,
        TIMEOUT_S=f"-{SENTINEL}",
        DROP_ROOT=str(tmp_path / SENTINEL),
        ALLOWED_ROOTS=f"{SENTINEL},/a/../{SENTINEL}",
    )
    assert problems(raw) == [
        "DROPBOX_PORT must be a positive whole number",
        "DROPBOX_DROP_ROOT is not a writable folder",
        "DROPBOX_MAX_FILE_MB must be a positive whole number",
        "DROPBOX_APP_KEY is missing",
        "DROPBOX_REFRESH_TOKEN is missing (or DROPBOX_REFRESH_TOKEN_FILE)",
        "DROPBOX_TIMEOUT_S must be a positive whole number",
        "DROPBOX_ALLOWED_ROOTS: folder 1 is not a Dropbox path like '/Clients/ACME'",
        "DROPBOX_ALLOWED_ROOTS: folder 2 is not a Dropbox path like '/Clients/ACME'",
    ]


def test_dropbox_problems_alone_are_refused(tmp_path: Path):
    raw = RawSettings(tmp_path)
    assert problems(raw.build(TIMEOUT_S="301")) == ["DROPBOX_TIMEOUT_S must be at most 300 seconds"]
    roots = ",".join(f"/r{number}" for number in range(21))
    assert problems(raw.build(ALLOWED_ROOTS=roots)) == [
        "DROPBOX_ALLOWED_ROOTS names more than 20 folders"
    ]


@pytest.mark.parametrize("value", ["8²", "٣", "８７", "0", "1" * 4301])
def test_a_number_outside_ascii_digits_is_refused_by_name_only(tmp_path: Path, value: str):
    raw = RawSettings(tmp_path).build(TIMEOUT_S=value)
    assert problems(raw) == ["DROPBOX_TIMEOUT_S must be a positive whole number"]
