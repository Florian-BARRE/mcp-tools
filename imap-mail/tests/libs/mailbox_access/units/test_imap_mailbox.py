# ====== Code Summary ======
# ImapMailbox: an IMAP failure (unreachable, refused login, a timeout, a socket, TLS or imaplib
# error during LOGIN, a failing command) reaches the caller as MAILBOX_UNAVAILABLE only; the
# server's text, the host and the password never reach the refusal nor the log.

# ====== Standard Library Imports ======
import imaplib
import ssl
from contextlib import contextmanager

# ====== Third-Party Library Imports ======
import pytest
from imap_tools.errors import ImapToolsError, MailboxLoginError
from imap_mail.libs.mailbox_access import (
    ImapMailbox,
    MailboxAccount,
    MailboxCategory,
    VerifiedImapOpener,
)
from mcp_server_base import Refusal
from support.builders import PASSWORD
from support.fakes import FakeImapBox, LogCapture, LoginBox

ACCOUNT = MailboxAccount(
    host="imap.internal.example", port=993, user="owner@example.com", password=PASSWORD
)


def _failing_opener(account: MailboxAccount):
    @contextmanager
    def opener():
        raise ImapToolsError(f"IMAP operation failed: {account.host} said {PASSWORD}")
        yield  # pragma: no cover

    return opener()


def test_an_imap_failure_is_a_fixed_refusal_without_detail():
    mailbox = ImapMailbox(ACCOUNT, 1000, opener=_failing_opener)
    with LogCapture() as logs, pytest.raises(Refusal) as caught, mailbox.open():
        pass
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    text = caught.value.public_text()
    assert PASSWORD not in text and "internal" not in text
    assert "ImapToolsError" in logs.text
    assert PASSWORD not in logs.text and "imap.internal" not in logs.text


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(f"timed out talking to imap.internal.example ({PASSWORD})"),
        ConnectionResetError(f"reset by imap.internal.example ({PASSWORD})"),
        ssl.SSLError(f"bad record from imap.internal.example ({PASSWORD})"),
        imaplib.IMAP4.abort(f"socket error: imap.internal.example {PASSWORD}"),
        imaplib.IMAP4.error(f"BAD LOGIN {PASSWORD}"),
        MailboxLoginError(("NO", [PASSWORD.encode()]), "OK"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_a_failing_login_is_a_fixed_refusal_without_detail(error: BaseException):
    box = LoginBox(error)
    mailbox = ImapMailbox(ACCOUNT, 1000, opener=VerifiedImapOpener(box_factory=box.factory))
    with LogCapture() as logs, pytest.raises(Refusal) as caught, mailbox.open():
        pass
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert PASSWORD not in caught.value.public_text()
    assert f"error={type(error).__name__}" in logs.text
    assert PASSWORD not in logs.text and "imap.internal" not in logs.text
    assert box.logged_out


def test_a_session_runs_on_the_opened_box():
    box = FakeImapBox(folders={"INBOX": {}})

    @contextmanager
    def opener(account: MailboxAccount):
        assert account is ACCOUNT
        yield box

    with ImapMailbox(ACCOUNT, 1000, opener=opener).open() as session:
        assert [info.name for info in session.folders()] == ["INBOX"]
