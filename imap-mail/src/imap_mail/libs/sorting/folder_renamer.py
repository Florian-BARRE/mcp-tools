# ====== Code Summary ======
# FolderRenamer: renames a mailbox folder (its messages and sub-folders follow it). INBOX and the
# special folders (Trash, Sent, Drafts, Junk, All mail...), the configured drafts folder, and any
# parent of one of them (renaming it would move them) are never renamed; a name already taken is
# refused. No message and no folder is ever deleted here.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import DraftsFolder, FolderInfo, Mailbox, MailboxCategory, SpecialUse
from .folder_name import FolderName
from .sorting_category import SortingCategory


class FolderRenamer(LoggerClass):
    """Rename folders of one mailbox, safely.

    Args:
        mailbox (Mailbox): The mailbox.
        drafts (DraftsFolder | None): Which folder holds the drafts; by default, the one flagged
            \\Drafts, else « Drafts ».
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
    def _protected(self, info: FolderInfo, listed: list[FolderInfo]) -> bool:
        return SpecialUse.is_protected(info) or self._drafts.holds_drafts(info, listed)

    def _editable(self, listed: list[FolderInfo], folder: str) -> FolderInfo:
        """The folder, when it exists, is not protected and holds no protected folder."""
        info = next((item for item in listed if item.name == folder), None)
        if info is None:
            raise Refusal(MailboxCategory.FOLDER_NOT_FOUND)
        prefix = folder + info.delim if info.delim else None
        if self._protected(info, listed) or any(
            prefix and other.name.startswith(prefix) and self._protected(other, listed)
            for other in listed
        ):
            raise Refusal(SortingCategory.SPECIAL_FOLDER)
        return info

    # =======================
    #   Public Methods
    # =======================
    def rename(self, folder: str, new_name: str) -> dict[str, Any]:
        """Rename `folder` to `new_name`; its messages and sub-folders follow it.

        Raises:
            Refusal: EMPTY_NAME, BAD_FOLDER_NAME, FOLDER_NOT_FOUND, SPECIAL_FOLDER, FOLDER_EXISTS,
                MAILBOX_UNAVAILABLE.
        """
        if not isinstance(new_name, str) or not new_name.strip():
            raise Refusal(SortingCategory.EMPTY_NAME)
        self.logger.info("START rename_folder")
        with self._mailbox.open() as session:
            listed = session.folders()
            info = self._editable(listed, folder)
            FolderName.checked(new_name, info.delim)
            if any(item.name == new_name for item in listed):
                raise Refusal(SortingCategory.FOLDER_EXISTS)
            session.rename(folder, new_name)
        self.logger.info("END rename_folder")
        return {"renamed": True, "folder": folder, "new_name": new_name}
