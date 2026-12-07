# ====== Code Summary ======
# ImapSession over an imap-tools double: folder flags in lower case, a NIL delimiter read as none,
# too many folders refused, drafts appended with \Draft \Seen and their new uid read from
# APPENDUID, a rename. The reads are tested on the fake IMAP server (integration).

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import ImapSession, MailboxCategory
from imap_mail.libs.mailbox_access.imap_session import MAX_FOLDERS
from mcp_server_base import Refusal
from support.builders import SampleMessages
from support.fakes import FakeFolderInfo, FakeImapBox, FakeStored


def _box() -> FakeImapBox:
    return FakeImapBox(
        folders={
            "INBOX": {
                "7": FakeStored(SampleMessages.report(), {"\\Seen", "\\Flagged"}),
                "8": FakeStored(SampleMessages.plain(), {"\\Seen"}),
            },
            "Drafts": {},
            "Parent": {},
        },
        folder_flags={"Drafts": ("\\Drafts",), "Parent": ("\\Noselect",)},
    )


def test_folders_carry_lower_case_flags():
    folders = {info.name: info for info in ImapSession(_box(), 1).folders()}
    assert folders["Parent"].flags == {"\\noselect"}
    assert folders["INBOX"].delim == "/"


def test_append_draft_sets_the_draft_flags_and_reads_the_new_uid():
    box = _box()
    uid = ImapSession(box, 1).append_draft("Drafts", b"Subject: x\r\n\r\nbody\r\n")
    assert uid == "201"
    assert box.appended[0][1] == "Drafts"
    assert sorted(box.appended[0][2]) == ["\\Draft", "\\Seen"]


def test_rename_renames_the_folder():
    box = _box()
    ImapSession(box, 1).rename("Parent", "Parent2")
    assert box.renamed == [("Parent", "Parent2")]


def test_a_nil_delimiter_is_no_delimiter():
    box = _box()
    box.list = lambda: [FakeFolderInfo("INBOX", "NIL", ())]
    assert ImapSession(box, 1).folders()[0].delim == ""


def test_too_many_folders_are_refused():
    box = _box()
    box.list = lambda: [FakeFolderInfo(f"F{n}", "/", ()) for n in range(MAX_FOLDERS + 1)]
    with pytest.raises(Refusal) as caught:
        ImapSession(box, 1).folders()
    assert caught.value.category is MailboxCategory.TOO_MANY_FOLDERS
