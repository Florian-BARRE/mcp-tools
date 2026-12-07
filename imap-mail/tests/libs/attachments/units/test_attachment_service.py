# ====== Code Summary ======
# AttachmentService on the sample mailbox: listing gives metadata only and never marks read;
# saving writes the chosen attachments into the task's folder; unknown index, no attachment, bad
# uid and bad task are refused, the task before the mailbox is opened.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.attachments import (
    AttachmentCategory,
    AttachmentExtractor,
    AttachmentSaver,
    AttachmentService,
    FileNamer,
    MessageFolderIndex,
    TnefUnpacker,
)
from imap_mail.libs.mailbox_access import MailboxCategory
from support.sample import SampleFolder, SampleMailbox, SampleMessage
from mcp_server_base import CommonCategory, Refusal, TaskDropArea
from support.builders import SampleMessages


def _saver(root: Path, max_bytes: int) -> AttachmentSaver:
    area = TaskDropArea(root, max_bytes)
    return AttachmentSaver(area, MessageFolderIndex(area, root, max_bytes), FileNamer(), max_bytes)


def _service(root: Path) -> tuple[AttachmentService, SampleMailbox]:
    mailbox = SampleMailbox(
        {
            "INBOX": SampleFolder(
                messages={
                    "7": SampleMessage(SampleMessages.report()),
                    "8": SampleMessage(SampleMessages.plain()),
                }
            )
        }
    )
    saver = _saver(root, 1000)
    return AttachmentService(mailbox, AttachmentExtractor(TnefUnpacker()), saver), mailbox


def test_list_gives_metadata_only(tmp_path: Path):
    service, _ = _service(tmp_path)
    answer = service.list_attachments("INBOX", "7")
    assert answer["subject"] == "CR copil novembre"
    assert answer["date"].startswith("2026-11-20")
    assert [a["filename"] for a in answer["attachments"]][1] == "CR copil 20-11.pdf"
    assert all("payload" not in a for a in answer["attachments"])


def test_save_writes_the_chosen_attachments(tmp_path: Path):
    service, _ = _service(tmp_path)
    answer = service.save_attachments("task_1", "INBOX", "7", [2])
    assert answer["relative_directory"] == "2026-11-20 - CR copil novembre - uid7"
    (saved,) = answer["files"]
    assert saved["status"] == "saved" and saved["filename"] == "CR copil 20-11.pdf"
    assert Path(saved["local_path"]).read_bytes() == b"%PDF-1.7 compte rendu"
    assert saved["draft_path"] == f"drop/{answer['relative_directory']}/CR copil 20-11.pdf"


def test_refusals(tmp_path: Path):
    service, mailbox = _service(tmp_path)
    cases = [
        (
            lambda: service.save_attachments("t", "INBOX", "7", [9]),
            AttachmentCategory.UNKNOWN_INDEX,
        ),
        (lambda: service.save_attachments("t", "INBOX", "8"), AttachmentCategory.NO_ATTACHMENT),
        (lambda: service.list_attachments("INBOX", "x"), MailboxCategory.BAD_UID),
        (lambda: service.list_attachments("Nope", "7"), MailboxCategory.FOLDER_NOT_FOUND),
        (lambda: service.list_attachments("INBOX", "99"), MailboxCategory.MESSAGE_NOT_FOUND),
    ]
    for call, category in cases:
        with pytest.raises(Refusal) as caught:
            call()
        assert caught.value.category is category
    opened = mailbox.opened
    with pytest.raises(Refusal) as caught:
        service.save_attachments("bad/task", "INBOX", "7")
    assert caught.value.category is CommonCategory.BAD_TASK
    assert mailbox.opened == opened


def test_an_unavailable_mailbox_is_refused(tmp_path: Path):
    saver = _saver(tmp_path, 10)
    service = AttachmentService(
        SampleMailbox({}, unavailable=True), AttachmentExtractor(TnefUnpacker()), saver
    )
    with pytest.raises(Refusal) as caught:
        service.list_attachments("INBOX", "1")
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
