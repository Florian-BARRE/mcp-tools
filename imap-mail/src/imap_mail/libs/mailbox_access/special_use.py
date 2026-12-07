# ====== Code Summary ======
# SpecialUse: the role of a folder a server or a client depends on (RFC 6154 SPECIAL-USE flags,
# then the usual names when a server announces none): inbox, drafts, sent, trash, junk, archive,
# all mail. A folder flagged so is never renamed, and nothing is moved into Trash or Junk (flag
# or usual name).

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum
from typing import Final

# ====== Local Project Imports ======
from .folder_info import FolderInfo

# ====== Constants ======
INBOX: Final[str] = "INBOX"
# Flags that make a folder special without a role of ours (Gmail's starred and important views,
# and a parent that holds no message).
_OTHER_SPECIAL_FLAGS: Final[frozenset[str]] = frozenset({"\\flagged", "\\important", "\\noselect"})


class SpecialUse(Enum):
    """A folder's role: (value, its flag, the usual names of a folder in that role)."""

    INBOX = ("inbox", "", ())
    DRAFTS = ("drafts", "\\drafts", ("drafts", "brouillons"))
    SENT = (
        "sent",
        "\\sent",
        ("sent", "sent items", "sent messages", "envoyés", "éléments envoyés"),
    )
    TRASH = ("trash", "\\trash", ("trash", "deleted items", "deleted messages", "corbeille"))
    JUNK = ("junk", "\\junk", ("junk", "spam", "courrier indésirable"))
    ARCHIVE = ("archive", "\\archive", ("archive", "archives"))
    ALL = ("all", "\\all", ())

    def __init__(self, label: str, flag: str, names: tuple[str, ...]) -> None:
        self.label = label
        self.flag = flag
        self.names = names

    @classmethod
    def of(cls, info: FolderInfo, by_name: bool = True) -> SpecialUse | None:
        """The role of a folder; None for a plain one.

        Args:
            info (FolderInfo): The folder.
            by_name (bool): When it has no SPECIAL-USE flag, guess from its last name level
                ("Corbeille"); False trusts the flags alone.
        """
        if info.name.upper() == INBOX:
            return cls.INBOX
        for role in cls:
            if role.flag and role.flag in info.flags:
                return role
        if not by_name:
            return None
        leaf = info.name.rsplit(info.delim, 1)[-1] if info.delim else info.name
        leaf = leaf.strip().lower()
        return next((role for role in cls if leaf in role.names), None)

    @classmethod
    def is_protected(cls, info: FolderInfo) -> bool:
        """True for a folder never renamed: INBOX, a SPECIAL-USE flag or another special flag."""
        return cls.of(info, by_name=False) is not None or bool(info.flags & _OTHER_SPECIAL_FLAGS)
