# ====== Code Summary ======
# FlagFinder: lists the flagged messages (\Flagged, the star) of one folder or of every folder,
# read only: folders are selected read-only, messages fetched headers only, never marked read.
# A quick view of the messages in progress, which a sorting client leaves alone. Without a folder
# the work is bounded as a whole: at most MAX_SCANNED_FOLDERS folders searched and MAX_TOTAL
# messages returned over all of them (`truncated` says when the budget cut the answer).

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import FolderInfo, Mailbox, MailboxCategory, MailboxSession
from .flag_category import FlagCategory

# ====== Constants ======
# A folder that cannot hold messages (a pure parent in the tree).
NO_SELECT: Final[str] = "\\noselect"
MAX_LIMIT: Final[int] = 500
DEFAULT_LIMIT: Final[int] = 200
MAX_SCANNED_FOLDERS: Final[int] = 200
MAX_TOTAL: Final[int] = 1_000


class FlagFinder(LoggerClass):
    """Find the flagged messages of one mailbox.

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
    def _folders(folders: list[FolderInfo], folder: str | None) -> list[str]:
        """The folders to search: the one asked for, or every selectable folder."""
        names = {info.name: info for info in folders}
        if folder is not None:
            if folder not in names:
                raise Refusal(MailboxCategory.FOLDER_NOT_FOUND)
            return [folder]
        selectable = [name for name, info in names.items() if NO_SELECT not in info.flags]
        if len(selectable) > MAX_SCANNED_FOLDERS:
            raise Refusal(FlagCategory.TOO_MANY_FOLDERS)
        return selectable

    @staticmethod
    def _entry(session: MailboxSession, folder: str, limit: int) -> dict[str, Any]:
        listed = [summary.describe() for summary in session.flagged(folder, limit)]
        return {"folder": folder, "count": len(listed), "messages": listed}

    # =======================
    #   Public Methods
    # =======================
    def find(self, folder: str | None = None, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
        """The flagged messages of `folder`, or of every selectable folder when it is None.

        Args:
            folder (str | None): One folder (full path as list_folders gives it), or None for all.
            limit (int): Most messages returned per folder (1 to 500).

        Returns:
            dict[str, Any]: `folders` (one entry per folder holding flagged messages: folder,
            count, messages with uid, date, sender, subject), `total` and `truncated` (the
            budget of MAX_TOTAL messages was reached: some folders may hold more).

        Raises:
            Refusal: BAD_LIMIT, FOLDER_NOT_FOUND, TOO_MANY_FOLDERS, MAILBOX_UNAVAILABLE.
        """
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
            raise Refusal(FlagCategory.BAD_LIMIT)
        self.logger.info(f"START find_flagged (one_folder={folder is not None}, limit={limit})")
        with self._mailbox.open() as session:
            names = self._folders(session.folders(), folder)
            entries, budget = [], MAX_TOTAL
            for name in names:
                if budget <= 0:
                    break
                entry = self._entry(session, name, min(limit, budget))
                budget -= entry["count"]
                entries.append(entry)
        found = [entry for entry in entries if entry["count"]]
        total = sum(entry["count"] for entry in found)
        truncated = budget <= 0
        self.logger.info(
            f"END find_flagged (folders={len(entries)}, total={total}, truncated={truncated})"
        )
        return {"folders": found, "total": total, "truncated": truncated}
