# ====== Code Summary ======
# MessageMover: moves messages from one folder to another with IMAP MOVE, the messages kept whole
# (reversible by moving back). The target must exist, differ from the source and be neither Trash,
# Junk nor the drafts folder; drafts never move: not out of the drafts folder, and no message
# flagged \Draft (checked by the session); every uid must be in the source, else nothing moves.
# Returns the new uids when the server says them (COPYUID), so a move can be undone.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import DraftsFolder, Mailbox, MailboxCategory, MessageUid, SpecialUse
from .sorting_category import SortingCategory

# ====== Constants ======
MAX_MOVED: Final[int] = 200
_NO_TARGET: Final[frozenset[SpecialUse]] = frozenset({SpecialUse.TRASH, SpecialUse.JUNK})


class MessageMover(LoggerClass):
    """Move messages between folders of one mailbox.

    Args:
        mailbox (Mailbox): The mailbox.
        drafts (DraftsFolder | None): Which folder holds the drafts (never a source nor a
            target); by default, the one flagged \\Drafts, else « Drafts ».
    """

    _mailbox: Mailbox
    _drafts: DraftsFolder

    def __init__(self, mailbox: Mailbox, drafts: DraftsFolder | None = None) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox
        self._drafts = drafts or DraftsFolder()

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _uids(uids: object) -> list[str]:
        """1 to 200 distinct checked uids, in the order given."""
        if not isinstance(uids, list) or not 1 <= len(uids) <= MAX_MOVED:
            raise Refusal(SortingCategory.BAD_UIDS)
        checked = [MessageUid.parse(uid).value for uid in uids]
        if len(set(checked)) != len(checked):
            raise Refusal(SortingCategory.BAD_UIDS)
        return checked

    # =======================
    #   Public Methods
    # =======================
    def move(self, folder: str, uids: list[str], to_folder: str) -> dict[str, Any]:
        """Move `uids` of `folder` into `to_folder`.

        Raises:
            Refusal: BAD_UIDS, BAD_UID, SAME_FOLDER, FOLDER_NOT_FOUND, SPECIAL_FOLDER (a Trash,
                Junk or drafts target), DRAFT_PROTECTED (the drafts folder as source, or a message
                flagged \\Draft), MOVE_UNSUPPORTED, MOVE_NOT_CONFIRMED, MESSAGE_NOT_FOUND,
                MAILBOX_UNAVAILABLE.
        """
        checked = self._uids(uids)
        if folder == to_folder:
            raise Refusal(SortingCategory.SAME_FOLDER)
        self.logger.info(f"START move_messages (count={len(checked)})")
        with self._mailbox.open() as session:
            listed = session.folders()
            folders = {info.name: info for info in listed}
            if folder not in folders or to_folder not in folders:
                raise Refusal(MailboxCategory.FOLDER_NOT_FOUND)
            if self._drafts.holds_drafts(folders[folder], listed):
                raise Refusal(MailboxCategory.DRAFT_PROTECTED)
            target = folders[to_folder]
            if SpecialUse.of(target) in _NO_TARGET or self._drafts.holds_drafts(target, listed):
                raise Refusal(SortingCategory.SPECIAL_FOLDER)
            uid_map = session.move(folder, checked, to_folder)
        self.logger.info(f"END move_messages (count={len(checked)}, mapped={uid_map is not None})")
        return {"folder": folder, "uids": checked, "moved_to": to_folder, "uid_map": uid_map}
