# ====== Code Summary ======
# DraftsFolder: which folder holds the drafts of a mailbox: the configured one, else the folder
# flagged \Drafts (SPECIAL-USE), else « Drafts ». One owner for the rule: the draft writer appends
# there, and sorting never moves a message out of it or renames it (nor a parent of it).

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Local Project Imports ======
from .folder_info import FolderInfo

# ====== Constants ======
DEFAULT_DRAFTS_FOLDER: Final[str] = "Drafts"
_DRAFTS_FLAG: Final[str] = "\\drafts"


class DraftsFolder:
    """The drafts folder of one mailbox.

    Args:
        configured (str | None): The configured folder; None finds it from the flags.
    """

    _configured: str | None

    def __init__(self, configured: str | None = None) -> None:
        self._configured = configured or None

    def name(self, folders: list[FolderInfo]) -> str:
        """The drafts folder among `folders` (configured, else flagged, else « Drafts »)."""
        if self._configured:
            return self._configured
        found = (info.name for info in folders if _DRAFTS_FLAG in info.flags)
        return next(found, DEFAULT_DRAFTS_FOLDER)

    def holds_drafts(self, info: FolderInfo, folders: list[FolderInfo]) -> bool:
        """True for the drafts folder and any folder flagged \\Drafts."""
        return info.name == self.name(folders) or _DRAFTS_FLAG in info.flags
