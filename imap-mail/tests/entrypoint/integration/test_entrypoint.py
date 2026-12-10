# ====== Code Summary ======
# The command line of imap-mail end to end in-process: check on a valid environment (mailbox
# reachable, or not: deferred), a refused configuration, purge of both roots, --version, and the
# default mailbox being IMAP built from the settings without connecting.

# ====== Standard Library Imports ======
import os
import time
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.entrypoint import ImapMailProgram, main
from imap_mail.libs import ImapMailbox
from imap_mail.libs.mailbox_access import VerifiedImapOpener
from support.sample import SampleMailbox
from mcp_server_base import CheckOutcome, ServerCli
from support.builders import PASSWORD, RawSettings
from support.fakes import LogCapture, LoginBox


def _program(tmp_path: Path, mailbox: SampleMailbox, **overrides: str) -> ImapMailProgram:
    return ImapMailProgram(RawSettings(tmp_path).build(**overrides), lambda _: mailbox)


def test_check_passes_on_a_valid_environment(tmp_path: Path):
    mailbox = SampleMailbox.with_sample()
    assert ServerCli(_program(tmp_path, mailbox)).run(["check"]) == 0
    assert mailbox.opened == 1


def test_an_unreachable_mailbox_defers(tmp_path: Path):
    program = _program(tmp_path, SampleMailbox({}, unavailable=True))
    program.load_settings()
    assert program.startup_check() is CheckOutcome.DEFERRED
    assert ServerCli(program).run(["check"]) == 0


def test_a_login_timeout_defers_without_remote_detail(tmp_path: Path):
    box = LoginBox(TimeoutError(f"imap.internal.example timed out ({PASSWORD})"))

    def imap_mailbox(settings):
        opener = VerifiedImapOpener(box_factory=box.factory)
        return ImapMailbox(settings.account, settings.limits.max_message_bytes, opener=opener)

    program = ImapMailProgram(RawSettings(tmp_path).build(), imap_mailbox)
    program.load_settings()
    with LogCapture() as logs:
        assert program.startup_check() is CheckOutcome.DEFERRED
    assert "error=TimeoutError" in logs.text
    assert PASSWORD not in logs.text and "imap.internal" not in logs.text
    assert "imap.example.com" not in logs.text


def test_check_refuses_a_broken_environment_without_values(tmp_path: Path):
    program = _program(tmp_path, SampleMailbox.with_sample(), IMAP_MAIL_PORT="")
    with LogCapture() as logs:
        assert ServerCli(program).run(["check"]) == 1
    assert "IMAP_MAIL_PORT" in logs.text and PASSWORD not in logs.text


def test_purge_cleans_both_roots(tmp_path: Path):
    raw = RawSettings(tmp_path)
    old = time.time() - 40 * 86_400
    for root in (raw.drop_root, raw.outbox_root):
        (root / "stale_task").mkdir()
        (root / "stale_task" / "a.txt").write_text("x", encoding="utf-8")
        os.utime(root / "stale_task" / "a.txt", (old, old))
        os.utime(root / "stale_task", (old, old))
    program = ImapMailProgram(raw.build(), lambda _: SampleMailbox({}))
    assert ServerCli(program).run(["purge", "--days", "30"]) == 0
    assert not (raw.drop_root / "stale_task").exists()
    assert not (raw.outbox_root / "stale_task").exists()


def test_the_default_mailbox_is_imap_and_does_not_connect_when_built(tmp_path: Path):
    program = ImapMailProgram(RawSettings(tmp_path).build())
    program.load_settings()
    assert len(program.tool_sets()) == 5
    assert isinstance(program._box, ImapMailbox)


def test_version(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out.startswith("imap-mail 0.3.1")
