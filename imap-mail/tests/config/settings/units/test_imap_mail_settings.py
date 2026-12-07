# ====== Code Summary ======
# Behaviour of ImapMailSettingsBuilder: a valid environment gives typed settings and the account
# with its defaults; a broken one is refused with every problem named, never a value; the IMAP
# password may come from a file; nothing secret is in the settings' repr; the files of a draft may
# be lowered under the fixed ceiling of ten, never raised above it; the layout has the proposed
# defaults and closed forms.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.config import ImapMailSettingsBuilder
from imap_mail.config.settings.imap_mail_settings import MAX_DRAFT_FILES
from imap_mail.libs.drafts.draft_file_reader import MAX_DRAFT_FILES as LIBS_MAX_DRAFT_FILES
from mcp_server_base import ConfigError
from support.builders import KEY, PASSWORD, RawSettings

MB = 1024 * 1024


def test_valid_environment_and_defaults(tmp_path: Path):
    raw = RawSettings(tmp_path)
    settings = ImapMailSettingsBuilder().build(raw.build())
    assert settings.server.port == 8100 and settings.server.mcp_keys == (KEY,)
    assert settings.task_area.roots == (raw.drop_root, raw.outbox_root)
    assert settings.task_area.max_file_bytes == MB and settings.task_area.max_files == 10
    limits = settings.limits
    assert (limits.draft_file_bytes, limits.draft_total_bytes, limits.draft_message_bytes) == (
        15 * MB,
        16 * MB,
        23 * MB,
    )
    account = settings.account
    assert (account.host, account.port, account.user) == (
        "imap.example.com",
        993,
        "owner@example.com",
    )
    assert account.password == PASSWORD and account.drafts_folder is None
    assert account.timeout_seconds == 30 and account.from_addresses == ()
    layout = settings.layout
    assert (layout.font_family, layout.font_size_px, layout.text_color, layout.max_width_px) == (
        "Arial, Helvetica, sans-serif",
        14,
        "#222222",
        680,
    )
    assert settings.signature is None
    assert KEY not in repr(settings) and PASSWORD not in repr(settings)


def test_the_limits_and_the_account_can_be_set(tmp_path: Path):
    raw = RawSettings(tmp_path).build(
        IMAP_MAIL_DRAFT_FILE_MB="5",
        IMAP_MAIL_DRAFT_TOTAL_MB="6",
        IMAP_MAIL_DRAFT_MESSAGE_MB="9",
        IMAP_MAIL_MAX_MESSAGE_MB="50",
        IMAP_MAIL_ACCOUNT_PORT="1993",
        IMAP_MAIL_DRAFTS_FOLDER="[Gmail]/Drafts",
        IMAP_MAIL_FROM_ADDRESSES="Alias <alias@example.com>, other@example.com",
        IMAP_MAIL_IMAP_TIMEOUT_S="60",
        IMAP_MAIL_LAYOUT_FONT="Georgia, serif",
        IMAP_MAIL_LAYOUT_FONT_SIZE_PX="16",
        IMAP_MAIL_LAYOUT_TEXT_COLOR="#000000",
        IMAP_MAIL_LAYOUT_MAX_WIDTH_PX="800",
    )
    settings = ImapMailSettingsBuilder().build(raw)
    assert settings.limits.draft_file_bytes == 5 * MB
    assert settings.limits.max_message_bytes == 50 * MB
    assert settings.account.port == 1993 and settings.account.timeout_seconds == 60
    assert settings.account.drafts_folder == "[Gmail]/Drafts"
    assert settings.account.from_addresses == ("Alias <alias@example.com>", "other@example.com")
    assert settings.layout.font_family == "Georgia, serif"
    assert (settings.layout.font_size_px, settings.layout.max_width_px) == (16, 800)
    assert settings.layout.text_color == "#000000"


def test_the_password_may_come_from_a_file(tmp_path: Path):
    secret = tmp_path / "imap_password"
    secret.write_text(PASSWORD + "\n", encoding="utf-8")
    raw = RawSettings(tmp_path).build(
        IMAP_MAIL_ACCOUNT_PASSWORD="", IMAP_MAIL_ACCOUNT_PASSWORD_FILE=str(secret)
    )
    assert ImapMailSettingsBuilder().build(raw).account.password == PASSWORD


def test_every_problem_is_named_without_its_value(tmp_path: Path):
    raw = RawSettings(tmp_path).build(
        IMAP_MAIL_PORT="eighty",
        IMAP_MAIL_MCP_TOKEN="",
        IMAP_MAIL_DROP_ROOT="/nonexistent-x",
        IMAP_MAIL_DRAFT_TOTAL_MB="0",
        IMAP_MAIL_ACCOUNT_HOST="",
        IMAP_MAIL_ACCOUNT_PORT="imap-port-x",
        IMAP_MAIL_ACCOUNT_PASSWORD="",
        IMAP_MAIL_FROM_ADDRESSES="not an address x7",
        IMAP_MAIL_IMAP_TIMEOUT_S="999",
        IMAP_MAIL_LAYOUT_FONT="Arial;}</style>x9",
        IMAP_MAIL_LAYOUT_TEXT_COLOR="red-x5",
        IMAP_MAIL_LAYOUT_FONT_SIZE_PX="99",
    )
    with pytest.raises(ConfigError) as caught:
        ImapMailSettingsBuilder().build(raw)
    problems = caught.value.problems
    for name in [
        "IMAP_MAIL_MCP_TOKEN",
        "IMAP_MAIL_PORT",
        "IMAP_MAIL_DROP_ROOT",
        "IMAP_MAIL_DRAFT_TOTAL_MB",
        "IMAP_MAIL_ACCOUNT_HOST",
        "IMAP_MAIL_ACCOUNT_PORT",
        "IMAP_MAIL_ACCOUNT_PASSWORD",
        "IMAP_MAIL_FROM_ADDRESSES",
        "IMAP_MAIL_IMAP_TIMEOUT_S",
        "IMAP_MAIL_LAYOUT_FONT",
        "IMAP_MAIL_LAYOUT_TEXT_COLOR",
        "IMAP_MAIL_LAYOUT_FONT_SIZE_PX",
    ]:
        assert any(problem.startswith(name + " ") for problem in problems), name
    text = str(caught.value)
    for value in ["eighty", "nonexistent-x", "imap-port-x", "x7", "999", "x9", "x5", "99"]:
        assert value not in text


def test_a_bad_imap_host_is_named_once(tmp_path: Path):
    raw = RawSettings(tmp_path).build(IMAP_MAIL_ACCOUNT_HOST="bad host/x")
    with pytest.raises(ConfigError) as caught:
        ImapMailSettingsBuilder().build(raw)
    assert caught.value.problems == ["IMAP_MAIL_ACCOUNT_HOST must be a host name or an address"]


def test_the_files_of_a_draft_cannot_pass_the_fixed_ceiling(tmp_path: Path):
    assert MAX_DRAFT_FILES == LIBS_MAX_DRAFT_FILES == 10
    with pytest.raises(ConfigError) as caught:
        ImapMailSettingsBuilder().build(RawSettings(tmp_path).build(IMAP_MAIL_MAX_FILES="11"))
    assert caught.value.problems == ["IMAP_MAIL_MAX_FILES must be at most 10 (files per draft)"]
    lowered = ImapMailSettingsBuilder().build(RawSettings(tmp_path).build(IMAP_MAIL_MAX_FILES="4"))
    assert lowered.task_area.max_files == 4
