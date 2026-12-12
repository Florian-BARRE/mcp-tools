# ====== Code Summary ======
# A server without MOVE but with UIDPLUS (OVH) is moved by UID COPY, UID STORE \Deleted and UID
# EXPUNGE of the moved uids only: the uid map comes from COPYUID, other messages already flagged
# \Deleted stay, a copy the server does not prove (no COPYUID) leaves the originals untouched, and
# an expunge the server refuses puts the flags back (MOVE_NOT_CONFIRMED). A server that announces
# MOVE still gets its single UID MOVE, even with UIDPLUS, and never a COPY.

# ====== Standard Library Imports ======
import ssl
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import (
    ImapMailbox,
    MailboxAccount,
    MailboxCategory,
    VerifiedImapOpener,
)
from imap_mail.libs.sorting import MessageMover
from mcp_server_base import Refusal
from support.builders import PASSWORD, SampleMessages
from support.fakes import FakeFolder, FakeImapServer, FakeMessage, SelfSignedCertificate

# ====== Constants ======
CLIENTS = "Clients"
NO_MOVE = ("IMAP4rev1", "UIDPLUS")


@pytest.fixture
def certificate(tmp_path: Path) -> tuple[Path, Path]:
    if not SelfSignedCertificate.available():
        pytest.skip("openssl is needed to make the test certificate")
    return SelfSignedCertificate.make(tmp_path)


def _folders() -> dict[str, FakeFolder]:
    return {
        "INBOX": FakeFolder(
            messages={
                1: FakeMessage(SampleMessages.report(), {"\\Seen"}),
                2: FakeMessage(SampleMessages.plain()),
                3: FakeMessage(SampleMessages.plain(), {"\\Deleted"}),
            }
        ),
        CLIENTS: FakeFolder(),
    }


def _mover(server: FakeImapServer, cert: Path) -> MessageMover:
    account = MailboxAccount("localhost", server.port, "owner@example.com", PASSWORD, 5.0)
    opener = VerifiedImapOpener(lambda: ssl.create_default_context(cafile=str(cert)))
    return MessageMover(ImapMailbox(account, 10_000_000, opener=opener))


def test_without_move_the_uids_are_copied_then_expunged_alone(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), capabilities=NO_MOVE)
    with server.running():
        answer = _mover(server, cert).move("INBOX", ["1", "2"], CLIENTS)
    assert answer["uid_map"] == {"1": "1", "2": "2"}
    assert set(server.folders[CLIENTS].messages) == {1, 2}
    assert server.folders[CLIENTS].messages[1].flags == {"\\Seen"}
    assert set(server.folders["INBOX"].messages) == {3}  # the other \Deleted one was not expunged
    verbs = server.verbs()
    assert verbs.count("UID COPY") == 1 and verbs.count("UID EXPUNGE") == 1
    assert "UID MOVE" not in verbs and "EXPUNGE" not in verbs
    assert verbs.index("UID COPY") < verbs.index("UID STORE") < verbs.index("UID EXPUNGE")


def test_a_server_that_announces_move_never_gets_a_copy(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), capabilities=("IMAP4rev1", "MOVE", "UIDPLUS"))
    with server.running():
        _mover(server, cert).move("INBOX", ["1"], CLIENTS)
    verbs = set(server.verbs())
    assert "UID MOVE" in verbs and not verbs & {"UID COPY", "UID STORE", "UID EXPUNGE", "EXPUNGE"}


def test_a_copy_without_copyuid_leaves_the_originals_alone(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), capabilities=NO_MOVE, copyuid=False)
    with server.running(), pytest.raises(Refusal) as caught:
        _mover(server, cert).move("INBOX", ["1"], CLIENTS)
    assert caught.value.category is MailboxCategory.MOVE_NOT_CONFIRMED
    assert 1 in server.folders["INBOX"].messages
    assert not set(server.verbs()) & {"UID STORE", "UID EXPUNGE"}


def test_a_refused_expunge_keeps_the_originals_unflagged(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), capabilities=NO_MOVE, fail_expunge=True)
    with server.running(), pytest.raises(Refusal) as caught:
        _mover(server, cert).move("INBOX", ["1"], CLIENTS)
    assert caught.value.category is MailboxCategory.MOVE_NOT_CONFIRMED
    assert server.folders["INBOX"].messages[1].flags == {"\\Seen"}
