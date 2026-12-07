# ====== Code Summary ======
# VerifiedImapOpener without the network: a context that does not check the server is refused
# before any connection; the box gets the checked context and the 30 s timeout; logout is always
# attempted. The real TLS refusal before LOGIN: integration/test_verified_imap_opener_tls.py.

# ====== Standard Library Imports ======
from __future__ import annotations

import ssl

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import MailboxAccount, VerifiedImapOpener
from support.builders import PASSWORD
from support.fakes import LoginBox


def _account(port: int) -> MailboxAccount:
    return MailboxAccount(host="localhost", port=port, user="owner@example.com", password=PASSWORD)


def test_a_context_that_does_not_check_the_server_is_refused():
    def lax() -> ssl.SSLContext:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        return context

    def no_box(*_args):
        raise AssertionError("no connection without a checked context")

    with pytest.raises(ssl.SSLError), VerifiedImapOpener(lax, no_box)(_account(993)):
        pass


def test_the_box_gets_the_checked_context_and_the_timeout_and_logs_out():
    seen: dict[str, object] = {}
    box = LoginBox(TimeoutError("timed out"))

    def factory(host, port, timeout, context):
        seen.update(host=host, port=port, timeout=timeout, context=context)
        return box

    with pytest.raises(TimeoutError), VerifiedImapOpener(box_factory=factory)(_account(993)):
        pass
    context = seen["context"]
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode is ssl.CERT_REQUIRED and context.check_hostname
    assert (seen["host"], seen["port"], seen["timeout"]) == ("localhost", 993, 30.0)
    assert box.logged_out
