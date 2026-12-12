# ====== Code Summary ======
# The real IMAP stack (VerifiedImapOpener, imaplib, imap-tools, ImapSession) against the in-process
# FakeImapServer over TLS, through the services the tools call: every read uses EXAMINE and
# BODY.PEEK and leaves the read state alone; moving is one UID MOVE after a read-write SELECT and
# returns the uid map; no STORE, EXPUNGE, DELETE or COPY is ever sent when MOVE is announced; a
# server with neither MOVE nor UIDPLUS is refused before anything is selected; accented folder
# names round-trip in modified UTF-7; a stalled server or a refused login is MAILBOX_UNAVAILABLE
# without detail; a draft is appended; drafts are neither moved nor renamed (no MOVE, RENAME or
# SELECT sent).

# ====== Standard Library Imports ======
import ssl
import time
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs import AttachmentExtractor, MessageView, SenderIdentities, TnefUnpacker
from imap_mail.libs.drafts import (
    DraftFileReader,
    DraftLayout,
    DraftLimits,
    DraftRenderer,
    DraftRequest,
    DraftStyle,
    DraftWriter,
    LightMarkupRenderer,
    MessageRef,
    ReplyQuote,
)
from imap_mail.libs.mailbox_access import (
    DraftsFolder,
    ImapMailbox,
    MailboxAccount,
    MailboxCategory,
    SearchQuery,
    VerifiedImapOpener,
)
from imap_mail.libs.reading import FolderReader, MessageReader
from imap_mail.libs.sorting import FolderCreator, FolderRenamer, MessageMover
from mcp_server_base import Refusal
from support.builders import PASSWORD, SampleMessages
from support.fakes import FakeFolder, FakeImapServer, FakeMessage, LogCapture, SelfSignedCertificate

FORBIDDEN = {"STORE", "UID STORE", "EXPUNGE", "UID EXPUNGE", "DELETE", "COPY", "UID COPY"}
CLIENTS = "Sociétés/Clients"


@pytest.fixture
def certificate(tmp_path: Path) -> tuple[Path, Path]:
    if not SelfSignedCertificate.available():
        pytest.skip("openssl is needed to make the test certificate")
    return SelfSignedCertificate.make(tmp_path)


def _folders() -> dict[str, FakeFolder]:
    return {
        "INBOX": FakeFolder(
            messages={
                1: FakeMessage(SampleMessages.report()),
                2: FakeMessage(SampleMessages.plain(), {"\\Seen", "\\Flagged"}),
            }
        ),
        CLIENTS: FakeFolder(),
        "Corbeille": FakeFolder(flags=("\\Trash",)),
        "Drafts": FakeFolder(flags=("\\Drafts",)),
    }


def _mailbox(server: FakeImapServer, cert: Path, timeout: float = 5.0) -> ImapMailbox:
    account = MailboxAccount("localhost", server.port, "owner@example.com", PASSWORD, timeout)
    opener = VerifiedImapOpener(lambda: ssl.create_default_context(cafile=str(cert)))
    return ImapMailbox(account, 10_000_000, opener=opener)


def test_reading_never_changes_a_flag(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders())
    with server.running():
        mailbox = _mailbox(server, cert)
        folders = FolderReader(mailbox).list_folders(with_counts=True)["folders"]
        reader = MessageReader(mailbox, MessageView(AttachmentExtractor(TnefUnpacker())))
        listed = reader.list_messages("INBOX", 20, 0, False)
        headers = reader.list_headers("INBOX", 0, 100, ["Message-ID"])
        found = reader.search("INBOX", SearchQuery(subject="copil", flagged=False), 20, 0)
        message = reader.get_message("INBOX", "1", 1000, 0)
    by_name = {entry["name"]: entry for entry in folders}
    assert by_name[CLIENTS]["messages"] == 0 and by_name["Corbeille"]["special"] == "trash"
    assert [row["uid"] for row in listed["messages"]] == ["2", "1"]
    assert listed["messages"][0]["flagged"] is True and listed["messages"][1]["seen"] is False
    assert [row["uid"] for row in headers["messages"]] == ["1", "2"]
    assert "Message-ID" in headers["messages"][0]["headers"]
    assert found["total"] == 1 and message["attachment_count"] == 3
    assert server.folders["INBOX"].messages[1].flags == set()
    verbs = set(server.verbs())
    assert "SELECT" not in verbs and "EXAMINE" in verbs and not verbs & FORBIDDEN
    fetches = [command for command in server.commands if " FETCH " in command.upper()]
    assert fetches and all("BODY[" not in command.upper() for command in fetches)
    assert "UID SEARCH" in verbs and "FETCH" in verbs  # the search, and the pages by number


def test_moving_uses_one_uid_move_and_maps_the_uids(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders())
    with server.running():
        answer = MessageMover(_mailbox(server, cert)).move("INBOX", ["1", "2"], CLIENTS)
    assert answer["uid_map"] == {"1": "1", "2": "2"}
    assert (
        set(server.folders[CLIENTS].messages) == {1, 2} and server.folders["INBOX"].messages == {}
    )
    assert server.verbs().count("UID MOVE") == 1 and "SELECT" in server.verbs()
    assert not set(server.verbs()) & FORBIDDEN
    move = next(command for command in server.commands if "UID MOVE" in command.upper())
    assert "Soci&AOk-t&AOk-s/Clients" in move


def test_a_missing_uid_moves_nothing(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders())
    with server.running(), pytest.raises(Refusal) as caught:
        MessageMover(_mailbox(server, cert)).move("INBOX", ["1", "9"], CLIENTS)
    assert caught.value.category is MailboxCategory.MESSAGE_NOT_FOUND
    assert "UID MOVE" not in server.verbs() and len(server.folders["INBOX"].messages) == 2


def test_a_server_without_move_is_refused_before_anything_is_selected(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), capabilities=("IMAP4rev1",))
    with server.running(), pytest.raises(Refusal) as caught:
        MessageMover(_mailbox(server, cert)).move("INBOX", ["1"], CLIENTS)
    assert caught.value.category is MailboxCategory.MOVE_UNSUPPORTED
    verbs = set(server.verbs())
    assert "SELECT" not in verbs and "UID MOVE" not in verbs and not verbs & FORBIDDEN


def test_move_announced_only_after_login_is_used(certificate):
    cert, key = certificate
    server = FakeImapServer(
        cert,
        key,
        _folders(),
        capabilities_before_login=("IMAP4rev1", "LITERAL+"),
    )
    with server.running():
        answer = MessageMover(_mailbox(server, cert)).move("INBOX", ["1", "2"], CLIENTS)
    assert answer["uid_map"] == {"1": "1", "2": "2"}
    assert server.verbs().count("UID MOVE") == 1 and server.folders["INBOX"].messages == {}


def test_folders_are_created_and_renamed_in_modified_utf7(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders())
    with server.running():
        mailbox = _mailbox(server, cert)
        FolderCreator(mailbox).create("Sociétés/Fournisseurs")
        FolderRenamer(mailbox).rename("Sociétés/Fournisseurs", "Sociétés/Achats")
    assert "Sociétés/Achats" in server.folders and "Sociétés/Fournisseurs" not in server.folders
    assert any("Soci&AOk-t&AOk-s/Fournisseurs" in command for command in server.commands)


def test_a_stalled_server_is_unavailable_within_the_timeout(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), stall=True)
    started = time.monotonic()
    with server.running(), pytest.raises(Refusal) as caught:
        FolderReader(_mailbox(server, cert, timeout=1.0)).list_folders()
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert time.monotonic() - started < 5


def test_a_refused_login_leaks_nothing(certificate):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders(), accept_login=False)
    with server.running(), LogCapture() as logs, pytest.raises(Refusal) as caught:
        FolderReader(_mailbox(server, cert)).list_folders()
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert PASSWORD not in caught.value.public_text() and PASSWORD not in logs.text
    assert "localhost" not in logs.text


def test_a_reply_draft_is_appended_with_draft_and_seen(certificate, tmp_path: Path):
    cert, key = certificate
    server = FakeImapServer(cert, key, _folders())
    (tmp_path / "outbox" / "t1").mkdir(parents=True)
    reader = DraftFileReader(
        tmp_path / "outbox", tmp_path / "drop", DraftLimits(10_000, 20_000, 10)
    )
    renderer = DraftRenderer(LightMarkupRenderer(), DraftLayout(DraftStyle()), ReplyQuote(), None)
    with server.running():
        writer = DraftWriter(
            _mailbox(server, cert),
            SenderIdentities("Owner <owner@example.com>"),
            None,
            reader,
            renderer,
            1_000_000,
        )
        answer = writer.create(
            "t1",
            DraftRequest(
                to=["julien@example.com"],
                subject="CR copil novembre",
                body="Merci,\n\n- **lu**",
                reply_to=MessageRef("INBOX", "1"),
                attach_messages=[MessageRef("INBOX", "2")],
            ),
        )
    assert answer["folder"] == "Drafts" and answer["draft_uid"] == "1"
    stored = server.folders["Drafts"].messages[1]
    assert b"In-Reply-To:" in stored.raw and b"Re: CR copil novembre" in stored.raw
    assert b"message/rfc822" in stored.raw
    append = next(command for command in server.commands if " APPEND " in command.upper())
    assert "\\Draft" in append and "\\Seen" in append
    assert server.folders["INBOX"].messages[1].flags == set()
    assert not set(server.verbs()) & FORBIDDEN and "SELECT" not in server.verbs()


def test_drafts_are_neither_moved_nor_renamed(certificate):
    cert, key = certificate
    folders = _folders()
    folders["Drafts"].messages[1] = FakeMessage(SampleMessages.plain(), {"\\Draft", "\\Seen"})
    folders["Perso"] = FakeFolder()
    folders["Perso/Brouillons"] = FakeFolder()
    server = FakeImapServer(cert, key, folders)
    with server.running():
        mailbox = _mailbox(server, cert)
        with pytest.raises(Refusal) as moved:
            MessageMover(mailbox).move("Drafts", ["1"], CLIENTS)
        drafts = DraftsFolder("Perso/Brouillons")
        with pytest.raises(Refusal) as renamed:
            FolderRenamer(mailbox, drafts).rename("Perso", "Autre")
    assert moved.value.category is MailboxCategory.DRAFT_PROTECTED
    assert renamed.value.category.value == "special_folder"
    assert not {"UID MOVE", "RENAME", "SELECT"} & set(server.verbs())
