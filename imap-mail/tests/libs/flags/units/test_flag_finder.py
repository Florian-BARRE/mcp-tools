# ====== Code Summary ======
# FlagFinder on the sample mailbox: every selectable folder, only those holding flags listed; one
# folder; unknown folder and an out-of-range limit refused; without a folder, too many folders
# refused and the total budget cuts the answer (truncated).

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.flags import FlagCategory, FlagFinder, flag_finder
from imap_mail.libs.mailbox_access import MailboxCategory
from support.sample import SampleFolder, SampleMailbox, SampleMessage
from mcp_server_base import Refusal
from support.builders import SampleMessages


def _mailbox() -> SampleMailbox:
    return SampleMailbox(
        {
            "INBOX": SampleFolder(
                messages={
                    "3": SampleMessage(SampleMessages.plain(), flagged=True),
                    "4": SampleMessage(SampleMessages.report(), flagged=True),
                    "5": SampleMessage(SampleMessages.plain()),
                }
            ),
            "Archive": SampleFolder(messages={"9": SampleMessage(SampleMessages.plain())}),
            "Parent": SampleFolder(flags=frozenset({"\\noselect"})),
        }
    )


def test_every_folder_lists_only_the_folders_with_flags():
    found = FlagFinder(_mailbox()).find()
    assert found["total"] == 2
    (inbox,) = found["folders"]
    assert inbox["folder"] == "INBOX" and [m["uid"] for m in inbox["messages"]] == ["4", "3"]
    assert inbox["messages"][0]["subject"] == "CR copil novembre"


def test_one_folder_and_the_limit():
    found = FlagFinder(_mailbox()).find("INBOX", limit=1)
    assert [m["uid"] for m in found["folders"][0]["messages"]] == ["4"]


def test_unknown_folder_is_refused():
    with pytest.raises(Refusal) as caught:
        FlagFinder(_mailbox()).find("Nope")
    assert caught.value.category is MailboxCategory.FOLDER_NOT_FOUND


@pytest.mark.parametrize("limit", [0, 501, -1, True])
def test_limit_out_of_range_is_refused(limit):
    mailbox = _mailbox()
    with pytest.raises(Refusal) as caught:
        FlagFinder(mailbox).find(None, limit)
    assert caught.value.category is FlagCategory.BAD_LIMIT
    assert mailbox.opened == 0


def test_every_folder_is_bounded_as_a_whole(monkeypatch):
    many = SampleMailbox(
        {f"F{n}": SampleFolder() for n in range(flag_finder.MAX_SCANNED_FOLDERS + 1)}
    )
    with pytest.raises(Refusal) as caught:
        FlagFinder(many).find()
    assert caught.value.category is FlagCategory.TOO_MANY_FOLDERS
    monkeypatch.setattr(flag_finder, "MAX_TOTAL", 3)
    folders = {
        f"F{n}": SampleFolder(
            messages={str(u): SampleMessage(SampleMessages.plain(), flagged=True) for u in (1, 2)}
        )
        for n in range(4)
    }
    found = FlagFinder(SampleMailbox(folders)).find()
    assert found["total"] == 3 and found["truncated"] is True
    assert [entry["count"] for entry in found["folders"]] == [2, 1]
    assert FlagFinder(_mailbox()).find()["truncated"] is False
