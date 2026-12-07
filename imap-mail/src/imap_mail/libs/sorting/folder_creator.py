# ====== Code Summary ======
# FolderCreator: creates a folder of the mailbox (sub-folders with the delimiter list_folders
# reports). A name already taken is refused; nothing else in the mailbox changes.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import Mailbox
from .folder_name import FolderName
from .sorting_category import SortingCategory


class FolderCreator(LoggerClass):
    """Create folders in one mailbox.

    Args:
        mailbox (Mailbox): The mailbox.
    """

    _mailbox: Mailbox

    def __init__(self, mailbox: Mailbox) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox

    def create(self, name: str) -> dict[str, Any]:
        """Create the folder `name` (full path, the mailbox's delimiter between levels).

        Raises:
            Refusal: EMPTY_NAME, BAD_FOLDER_NAME, FOLDER_EXISTS, MAILBOX_UNAVAILABLE.
        """
        if not isinstance(name, str) or not name.strip():
            raise Refusal(SortingCategory.EMPTY_NAME)
        self.logger.info("START create_folder")
        with self._mailbox.open() as session:
            folders = session.folders()
            delimiter = next((info.delim for info in folders if info.delim), "")
            FolderName.checked(name, delimiter)
            if any(info.name == name for info in folders):
                raise Refusal(SortingCategory.FOLDER_EXISTS)
            session.create_folder(name)
        self.logger.info("END create_folder")
        return {"created": True, "folder": name}
