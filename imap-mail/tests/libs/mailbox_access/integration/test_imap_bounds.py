# ====== Code Summary ======
# The bounds of ImapSession's reads on the fake IMAP server: a whole-folder page is fetched by
# sequence numbers without any search; row header fields are a partial fetch, so a huge header is
# never sent whole; a message over the limit is refused from its announced size with no body
# requested; a body is a partial fetch; a search over 10000 matches and a mailbox over 1000 folders
# are refused; a NIL delimiter is no delimiter; a draft is never moved (no UID MOVE sent);
# unsolicited FETCH flag updates interleaved by the server never become rows; a response line
# over MAX_RESPONSE_LINE_BYTES (1 MiB) is refused as mailbox_unavailable, quoting nothing, while
# a long one within it is capped as too_many_results.

# ====== Standard Library Imports ======
import ssl
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import (
    ImapMailbox,
    MailboxAccount,
    MailboxCategory,
    PageRequest,
    SearchQuery,
    VerifiedImapOpener,
)
from imap_mail.libs.mailbox_access.imap_fetch import HEADER_FIELDS_BYTES
from imap_mail.libs.mailbox_access.imap_session import MAX_FOLDERS, MAX_SEARCH_RESULTS
from imap_mail.libs.mailbox_access.verified_imap_opener import MAX_RESPONSE_LINE_BYTES
from mcp_server_base import Refusal
from support.builders import PASSWORD
from support.fakes import (
    FakeFolder,
    FakeImapServer,
    FakeMessage,
    LogCapture,
    SelfSignedCertificate,
)


@pytest.fixture
def certificate(tmp_path: Path) -> tuple[Path, Path]:
    if not SelfSignedCertificate.available():
        pytest.skip("openssl is needed to make the test certificate")
    return SelfSignedCertificate.make(tmp_path)


def _raw(n: int, subject: str = "", body: bytes = b"corps") -> bytes:
    return (
        f"From: a{n}@example.com\r\nTo: b@example.com\r\nSubject: {subject or f'm{n}'}\r\n"
        f"Message-ID: <m{n}@example.com>\r\nDate: Fri, 20 Nov 2026 10:00:00 +0100\r\n\r\n"
    ).encode() + body


def _server(certificate, folders: dict[str, FakeFolder], **options) -> FakeImapServer:
    cert, key = certificate
    return FakeImapServer(cert, key, folders, **options)


def _mailbox(server: FakeImapServer, cert: Path, max_bytes: int = 10_000_000) -> ImapMailbox:
    account = MailboxAccount("localhost", server.port, "owner@example.com", PASSWORD, 5.0)
    opener = VerifiedImapOpener(lambda: ssl.create_default_context(cafile=str(cert)))
    return ImapMailbox(account, max_bytes, opener=opener)


def _inbox(count: int) -> dict[str, FakeFolder]:
    return {"INBOX": FakeFolder(messages={n: FakeMessage(_raw(n)) for n in range(1, count + 1)})}


def test_a_whole_folder_page_is_fetched_by_number_without_search(certificate):
    server = _server(certificate, _inbox(5))
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        newest = session.page("INBOX", PageRequest(offset=2, limit=2))
        oldest = session.page("INBOX", PageRequest(offset=4, limit=3, newest_first=False))
    assert newest.total == 5 and [row.uid for row in newest.rows] == ["3", "2"]
    assert [row.uid for row in oldest.rows] == ["5"]
    assert "UID SEARCH" not in server.verbs()
    assert any(command.split()[1:3] == ["FETCH", "2:3"] for command in server.commands)


def test_a_huge_header_is_never_sent_whole(certificate):
    folders = {"INBOX": FakeFolder(messages={1: FakeMessage(_raw(1, subject="x" * 200_000))})}
    server = _server(certificate, folders)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        page = session.page("INBOX", PageRequest())
    assert len(page.rows) == 1 and server.content_bytes <= HEADER_FIELDS_BYTES


def test_a_message_over_the_limit_is_refused_before_its_body_is_asked(certificate):
    folders = {"INBOX": FakeFolder(messages={1: FakeMessage(_raw(1, body=b"x" * 5000))})}
    server = _server(certificate, folders)
    with server.running(), _mailbox(server, certificate[0], max_bytes=1000).open() as session:
        with pytest.raises(Refusal) as caught:
            session.fetch("INBOX", "1")
        assert caught.value.category is MailboxCategory.MESSAGE_TOO_LARGE
        with pytest.raises(Refusal) as lower:
            session.fetch("INBOX", "1", max_bytes=10)
        assert lower.value.category is MailboxCategory.MESSAGE_TOO_LARGE
    assert server.content_bytes == 0
    assert not any("BODY.PEEK[]" in command for command in server.commands)
    assert server.verbs().count("EXAMINE") == 2  # size and body in the same selection


def test_a_body_is_a_partial_fetch_in_one_selection(certificate):
    server = _server(certificate, _inbox(1))
    with server.running(), _mailbox(server, certificate[0], max_bytes=4096).open() as session:
        message = session.fetch("INBOX", "1")
        with pytest.raises(Refusal) as missing:
            session.fetch("INBOX", "9")
    assert message.raw == _raw(1) and missing.value.category is MailboxCategory.MESSAGE_NOT_FOUND
    assert any("BODY.PEEK[]<0.4097>" in command for command in server.commands)


def test_a_search_over_the_ceiling_is_refused(certificate):
    server = _server(certificate, _inbox(MAX_SEARCH_RESULTS + 1))
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        with pytest.raises(Refusal) as caught:
            session.page("INBOX", PageRequest(query=SearchQuery(seen=False)))
    assert caught.value.category is MailboxCategory.TOO_MANY_RESULTS
    assert server.content_bytes == 0


def test_too_many_folders_and_a_nil_delimiter(certificate):
    many = {f"F{n}": FakeFolder() for n in range(MAX_FOLDERS + 1)}
    server = _server(certificate, many)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        with pytest.raises(Refusal) as caught:
            session.folders()
    assert caught.value.category is MailboxCategory.TOO_MANY_FOLDERS
    flat = _server(certificate, _inbox(1), delimiter=b"NIL")
    with flat.running(), _mailbox(flat, certificate[0]).open() as session:
        assert [(info.name, info.delim) for info in session.folders()] == [("INBOX", "")]


def test_flagged_and_thread_headers(certificate):
    folders = _inbox(3)
    for n in (1, 3):
        folders["INBOX"].messages[n].flags.add("\\Flagged")
    server = _server(certificate, folders)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        flagged = session.flagged("INBOX", 5)
        in_reply_to, references = session.thread_headers("INBOX", "2")
    assert [summary.uid for summary in flagged] == ["3", "1"]
    assert in_reply_to == "<m2@example.com>" and references == ["<m2@example.com>"]
    assert not any("BODY.PEEK[]" in command for command in server.commands)


def test_a_draft_is_never_moved(certificate):
    folders = _inbox(2)
    folders["INBOX"].messages[2].flags.add("\\Draft")
    folders["Clients"] = FakeFolder()
    server = _server(certificate, folders)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        with pytest.raises(Refusal) as caught:
            session.move("INBOX", ["1", "2"], "Clients")
    assert caught.value.category is MailboxCategory.DRAFT_PROTECTED
    assert "UID MOVE" not in server.verbs() and set(folders["INBOX"].messages) == {1, 2}


def test_unsolicited_flag_updates_never_become_rows(certificate):
    folders = _inbox(4)
    folders["INBOX"].messages[3].flags.add("\\Flagged")
    server = _server(certificate, folders, unsolicited=True)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        whole = session.page("INBOX", PageRequest(limit=2))
        found = session.page("INBOX", PageRequest(query=SearchQuery(flagged=True), limit=5))
        flagged = session.flagged("INBOX", 5)
        message = session.fetch("INBOX", "2")
    assert [row.uid for row in whole.rows] == ["4", "3"]
    assert all(row.subject for row in whole.rows)
    assert [row.uid for row in found.rows] == ["3"] and found.rows[0].subject == "m3"
    assert [summary.uid for summary in flagged] == ["3"]
    assert message.raw == _raw(2)


def test_a_long_search_line_within_the_bound_is_capped_not_failed(certificate):
    # 300 KiB of uids: a folder of about 40 000 matches, over the result cap, under the line bound.
    server = _server(certificate, _inbox(2), search_line_bytes=300 * 1024)
    with server.running(), _mailbox(server, certificate[0]).open() as session:
        with pytest.raises(Refusal) as caught:
            session.page("INBOX", PageRequest(query=SearchQuery(seen=False)))
    assert caught.value.category is MailboxCategory.TOO_MANY_RESULTS
    assert MAX_RESPONSE_LINE_BYTES == 1024 * 1024


def test_an_over_long_response_line_is_refused_cleanly(certificate):
    server = _server(certificate, _inbox(2), search_line_bytes=MAX_RESPONSE_LINE_BYTES + 10)
    with server.running(), LogCapture() as logs:
        mailbox = _mailbox(server, certificate[0])
        with pytest.raises(Refusal) as caught, mailbox.open() as session:
            session.page("INBOX", PageRequest(query=SearchQuery(seen=False)))
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert "got more than" not in logs.text and "1 1 1" not in logs.text
