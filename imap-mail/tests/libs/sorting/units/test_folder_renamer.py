# ====== Code Summary ======
# FolderRenamer: a folder is renamed with its messages; INBOX, special, unknown and taken names
# are refused and nothing changes; the drafts folder (configured or flagged) and any parent of a
# protected folder are never renamed.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.sorting import FolderRenamer, SortingCategory
from imap_mail.libs.mailbox_access import DraftsFolder, MailboxCategory
from support.sample import SampleFolder, SampleMailbox, SampleMessage
from mcp_server_base import Refusal
from support.builders import SampleMessages


def _mailbox() -> SampleMailbox:
    return SampleMailbox(
        {
            "INBOX": SampleFolder(),
            "Trash": SampleFolder(flags=frozenset({"\\trash"})),
            "Travail/France Travail": SampleFolder(
                messages={"1": SampleMessage(SampleMessages.plain())}
            ),
            "Taken": SampleFolder(),
        }
    )


def test_a_folder_is_renamed_with_its_messages():
    mailbox = _mailbox()
    answer = FolderRenamer(mailbox).rename("Travail/France Travail", "Travail/France-Travail")
    assert answer == {
        "renamed": True,
        "folder": "Travail/France Travail",
        "new_name": "Travail/France-Travail",
    }
    assert "1" in mailbox.folders["Travail/France-Travail"].messages


@pytest.mark.parametrize(
    ("folder", "new_name", "category"),
    [
        ("INBOX", "Box", SortingCategory.SPECIAL_FOLDER),
        ("inbox", "Box", MailboxCategory.FOLDER_NOT_FOUND),
        ("Trash", "Bin", SortingCategory.SPECIAL_FOLDER),
        ("Nope", "Other", MailboxCategory.FOLDER_NOT_FOUND),
        ("Travail/France Travail", "Taken", SortingCategory.FOLDER_EXISTS),
        ("Travail/France Travail", "  ", SortingCategory.EMPTY_NAME),
    ],
)
def test_refused_renames_change_nothing(folder, new_name, category):
    mailbox = _mailbox()
    before = set(mailbox.folders)
    with pytest.raises(Refusal) as caught:
        FolderRenamer(mailbox).rename(folder, new_name)
    assert caught.value.category is category
    assert set(mailbox.folders) == before


@pytest.mark.parametrize(
    ("configured", "folder"),
    [
        ("Perso/Brouillons", "Perso/Brouillons"),  # the configured drafts folder
        ("Perso/Brouillons", "Perso"),  # its parent: renaming it would move the drafts
        (None, "Comptes"),  # the parent of a folder flagged \Sent
        (None, "Comptes/Brouillons"),  # flagged \Drafts
    ],
)
def test_drafts_and_parents_of_protected_folders_are_never_renamed(configured, folder):
    mailbox = SampleMailbox(
        {
            "INBOX": SampleFolder(),
            "Perso": SampleFolder(),
            "Perso/Brouillons": SampleFolder(),
            "Comptes": SampleFolder(),
            "Comptes/Envoyés": SampleFolder(flags=frozenset({"\\sent"})),
            "Comptes/Brouillons": SampleFolder(flags=frozenset({"\\drafts"})),
        }
    )
    before = set(mailbox.folders)
    with pytest.raises(Refusal) as caught:
        FolderRenamer(mailbox, DraftsFolder(configured)).rename(folder, "Autre")
    assert caught.value.category is SortingCategory.SPECIAL_FOLDER
    assert set(mailbox.folders) == before
