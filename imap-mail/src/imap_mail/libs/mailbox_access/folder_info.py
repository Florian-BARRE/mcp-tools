# ====== Code Summary ======
# FolderInfo: one folder of the mailbox, its full name, its flags (lower case) and its delimiter.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FolderInfo:
    """One folder of the mailbox.

    Attributes:
        name (str): Its full path, delimiter included ("Travail/France Travail").
        flags (frozenset[str]): Its flags, lower case ("\\noselect", "\\trash").
        delim (str): The hierarchy delimiter ("/" or ".").
    """

    name: str
    flags: frozenset[str]
    delim: str
