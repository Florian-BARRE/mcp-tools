# ====== Code Summary ======
# MessageMover and FolderCreator: messages move whole with their uid map; bad uids, the same
# folder, an unknown folder, Trash, Junk or the drafts folder as target, the drafts folder as
# source, a message flagged \Draft, a missing uid and a server without MOVE move nothing; folders
# are created once, with checked names.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import DraftsFolder, MailboxCategory
from imap_mail.libs.sorting import FolderCreator, MessageMover, SortingCategory
from mcp_server_base import Refusal
from support.builders import SampleMessages
from support.sample import SampleFolder, SampleMailbox, SampleMessage


def _mailbox(can_move: bool = True) -> SampleMailbox:
    return SampleMailbox(
        {
            "INBOX": SampleFolder(
                messages={
                    "1": SampleMessage(SampleMessages.plain(), seen=True),
                    "2": SampleMessage(SampleMessages.report(), seen=True, flagged=True),
                }
            ),
            "Clients": SampleFolder(),
            "Corbeille": SampleFolder(),
            "Spam": SampleFolder(flags=frozenset({"\\junk"})),
            "Brouillons": SampleFolder(
                flags=frozenset({"\\drafts"}),
                messages={"5": SampleMessage(SampleMessages.plain(), draft=True)},
            ),
            "Perso": SampleFolder(messages={"6": SampleMessage(SampleMessages.plain())}),
        },
        can_move=can_move,
    )


def test_messages_move_whole_with_their_flags():
    mailbox = _mailbox()
    answer = MessageMover(mailbox).move("INBOX", ["1", "2"], "Clients")
    assert answer == {
        "folder": "INBOX",
        "uids": ["1", "2"],
        "moved_to": "Clients",
        "uid_map": {"1": "1", "2": "2"},
    }
    assert mailbox.folders["Clients"].messages["2"].flagged is True


@pytest.mark.parametrize(
    ("arguments", "category", "can_move"),
    [
        (("INBOX", [], "Clients"), SortingCategory.BAD_UIDS, True),
        (("INBOX", ["1", "1"], "Clients"), SortingCategory.BAD_UIDS, True),
        (("INBOX", [str(n) for n in range(201)], "Clients"), SortingCategory.BAD_UIDS, True),
        (("INBOX", ["1 OR 2"], "Clients"), MailboxCategory.BAD_UID, True),
        (("INBOX", ["1"], "INBOX"), SortingCategory.SAME_FOLDER, True),
        (("INBOX", ["1"], "Nope"), MailboxCategory.FOLDER_NOT_FOUND, True),
        (("INBOX", ["1"], "Corbeille"), SortingCategory.SPECIAL_FOLDER, True),
        (("INBOX", ["1"], "Spam"), SortingCategory.SPECIAL_FOLDER, True),
        (("INBOX", ["1", "9"], "Clients"), MailboxCategory.MESSAGE_NOT_FOUND, True),
        (("INBOX", ["1"], "Clients"), MailboxCategory.MOVE_UNSUPPORTED, False),
        (("Brouillons", ["5"], "Clients"), MailboxCategory.DRAFT_PROTECTED, True),
        (("INBOX", ["1"], "Brouillons"), SortingCategory.SPECIAL_FOLDER, True),
    ],
)
def test_refused_moves_move_nothing(arguments, category, can_move):
    mailbox = _mailbox(can_move)
    with pytest.raises(Refusal) as caught:
        MessageMover(mailbox).move(*arguments)
    assert caught.value.category is category
    assert set(mailbox.folders["INBOX"].messages) == {"1", "2"}


@pytest.mark.parametrize(
    ("name", "category"),
    [
        ("", SortingCategory.EMPTY_NAME),
        ("Clients", SortingCategory.FOLDER_EXISTS),
        ("Clients//Acme", SortingCategory.BAD_FOLDER_NAME),
        ("Clients/\r\nAcme", SortingCategory.BAD_FOLDER_NAME),
        ("x" * 201, SortingCategory.BAD_FOLDER_NAME),
    ],
)
def test_refused_folders(name, category):
    mailbox = _mailbox()
    with pytest.raises(Refusal) as caught:
        FolderCreator(mailbox).create(name)
    assert caught.value.category is category


def test_a_folder_is_created():
    mailbox = _mailbox()
    assert FolderCreator(mailbox).create("Clients/Acme") == {
        "created": True,
        "folder": "Clients/Acme",
    }
    assert "Clients/Acme" in mailbox.folders


def test_a_draft_never_moves_from_anywhere():
    mailbox = _mailbox()
    mailbox.folders["INBOX"].messages["3"] = SampleMessage(SampleMessages.plain(), draft=True)
    with pytest.raises(Refusal) as caught:
        MessageMover(mailbox).move("INBOX", ["1", "3"], "Clients")
    assert caught.value.category is MailboxCategory.DRAFT_PROTECTED
    assert set(mailbox.folders["INBOX"].messages) == {"1", "2", "3"}


def test_the_configured_drafts_folder_is_protected():
    mailbox = _mailbox()
    with pytest.raises(Refusal) as caught:
        MessageMover(mailbox, DraftsFolder("Perso")).move("Perso", ["6"], "Clients")
    assert caught.value.category is MailboxCategory.DRAFT_PROTECTED
    assert set(mailbox.folders["Perso"].messages) == {"6"}
