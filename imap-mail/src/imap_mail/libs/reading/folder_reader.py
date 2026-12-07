# ====== Code Summary ======
# FolderReader: the folders of the mailbox (name, delimiter, selectable, special role, and on
# demand their counters) and the counters of one folder. Read only: STATUS never selects a folder.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import FolderInfo, Mailbox, MailboxSession, SpecialUse
from .reading_category import ReadingCategory

# ====== Constants ======
NO_SELECT: Final[str] = "\\noselect"
MAX_COUNTED_FOLDERS: Final[int] = 500


class FolderReader(LoggerClass):
    """Read the folders of one mailbox.

    Args:
        mailbox (Mailbox): The mailbox read.
    """

    _mailbox: Mailbox

    def __init__(self, mailbox: Mailbox) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _entry(session: MailboxSession, info: FolderInfo, with_counts: bool) -> dict[str, Any]:
        selectable = NO_SELECT not in info.flags
        role = SpecialUse.of(info)
        entry: dict[str, Any] = {
            "name": info.name,
            "delimiter": info.delim,
            "selectable": selectable,
            "special": role.label if role else None,
        }
        if with_counts and selectable:
            status = session.status(info.name)
            entry["messages"] = status.messages
            entry["unseen"] = status.unseen
        return entry

    # =======================
    #   Public Methods
    # =======================
    def list_folders(self, with_counts: bool = False) -> dict[str, Any]:
        """Every folder, with its message and unread counts when asked.

        Raises:
            Refusal: TOO_MANY_FOLDERS (counts over 500 folders), MAILBOX_UNAVAILABLE.
        """
        self.logger.info(f"START list_folders (with_counts={bool(with_counts)})")
        with self._mailbox.open() as session:
            folders = session.folders()
            if with_counts and len(folders) > MAX_COUNTED_FOLDERS:
                raise Refusal(ReadingCategory.TOO_MANY_FOLDERS)
            entries = [self._entry(session, info, bool(with_counts)) for info in folders]
        self.logger.info(f"END list_folders (folders={len(entries)})")
        return {"folders": entries}

    def folder_status(self, folder: str) -> dict[str, Any]:
        """The counters of one folder.

        Raises:
            Refusal: FOLDER_NOT_FOUND, MAILBOX_UNAVAILABLE.
        """
        self.logger.info("START folder_status")
        with self._mailbox.open() as session:
            status = session.status(folder)
        self.logger.info("END folder_status")
        return {"folder": folder, **status.describe()}
