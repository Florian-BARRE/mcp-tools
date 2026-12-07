# ====== Code Summary ======
# MessageReader and FolderReader on the sample mailbox: newest and oldest first pages with the
# total, unseen only, search refusing an empty query, a long HTML-only body read in pages, the
# attachments numbered as list_attachments does, nothing marked read; folder counts bounded.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs import AttachmentExtractor, MessageView, TnefUnpacker
from imap_mail.libs.mailbox_access import MailboxCategory, SearchQuery
from imap_mail.libs.reading import FolderReader, MessageReader, ReadingCategory
from mcp_server_base import Refusal
from support.builders import SampleMessages
from support.sample import SampleFolder, SampleMailbox, SampleMessage

HTML_ONLY = (
    b"From: a@example.com\r\nSubject: long\r\nDate: Fri, 20 Nov 2026 10:00:00 +0100\r\n"
    b"Content-Type: text/html; charset=utf-8\r\n\r\n<p>"
    + b"mot " * 3000
    + b'</p><a href="https://example.com/x">lien</a><script>evil()</script>'
)


def _mailbox() -> SampleMailbox:
    return SampleMailbox(
        {
            "INBOX": SampleFolder(
                messages={
                    "1": SampleMessage(SampleMessages.report(), seen=True),
                    "2": SampleMessage(SampleMessages.plain()),
                    "3": SampleMessage(HTML_ONLY, flagged=True),
                }
            )
        }
    )


def _reader(mailbox) -> MessageReader:
    return MessageReader(mailbox, MessageView(AttachmentExtractor(TnefUnpacker())))


def test_pages_in_both_orders():
    reader = _reader(_mailbox())
    newest = reader.list_messages("INBOX", 2, 0, False)
    assert newest["total"] == 3 and [m["uid"] for m in newest["messages"]] == ["3", "2"]
    assert [m["uid"] for m in reader.list_messages("INBOX", 2, 2, False)["messages"]] == ["1"]
    assert [m["uid"] for m in reader.list_messages("INBOX", 20, 0, True)["messages"]] == ["3", "2"]
    oldest = reader.list_headers("INBOX", 1, 1, None)
    assert [m["uid"] for m in oldest["messages"]] == ["2"] and "headers" not in oldest["messages"][
        0
    ]


def test_search_needs_a_criterion():
    reader = _reader(_mailbox())
    with pytest.raises(Refusal) as caught:
        reader.search("INBOX", SearchQuery(), 20, 0)
    assert caught.value.category is ReadingCategory.NO_CRITERION
    assert reader.search("INBOX", SearchQuery(flagged=True), 20, 0)["total"] == 1


def test_a_long_html_body_is_read_in_pages_and_nothing_is_marked_read():
    mailbox = _mailbox()
    reader = _reader(mailbox)
    first = reader.get_message("INBOX", "3", 5000, 0)
    body = first["body"]
    assert body["source"] == "html_converted" and body["truncated"] is True
    assert len(body["text"]) == 5000 and body["next_offset"] == 5000
    last = reader.get_message("INBOX", "3", 100_000, body["next_offset"])["body"]
    assert last["next_offset"] is None and "lien (https://example.com/x)" in last["text"]
    assert "evil" not in last["text"]
    assert mailbox.folders["INBOX"].messages["3"].seen is False
    report = reader.get_message("INBOX", "1", 1000, 0)
    assert [a["index"] for a in report["attachments"]] == [1, 2, 3]
    assert report["seen"] is True and report["message_id"]


@pytest.mark.parametrize(
    ("arguments", "category"),
    [
        (("INBOX", "x", 10, 0), MailboxCategory.BAD_UID),
        (("INBOX", "1", 0, 0), ReadingCategory.BAD_BODY_SIZE),
        (("INBOX", "1", 10, -1), ReadingCategory.BAD_BODY_SIZE),
        (("Nope", "1", 10, 0), MailboxCategory.FOLDER_NOT_FOUND),
        (("INBOX", "9", 10, 0), MailboxCategory.MESSAGE_NOT_FOUND),
    ],
)
def test_get_message_refusals(arguments, category):
    with pytest.raises(Refusal) as caught:
        _reader(_mailbox()).get_message(*arguments)
    assert caught.value.category is category


def test_folder_counts_are_bounded():
    many = SampleMailbox({f"F{n}": SampleFolder() for n in range(501)})
    assert len(FolderReader(many).list_folders()["folders"]) == 501
    with pytest.raises(Refusal) as caught:
        FolderReader(many).list_folders(with_counts=True)
    assert caught.value.category is ReadingCategory.TOO_MANY_FOLDERS
    status = FolderReader(_mailbox()).folder_status("INBOX")
    assert (status["messages"], status["unseen"]) == (3, 2)
