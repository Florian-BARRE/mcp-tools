# ====== Code Summary ======
# EntryKind: what a Dropbox entry is, a file or a folder (the closed set the tools show).

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum


class EntryKind(str, Enum):
    """What a Dropbox entry is."""

    FILE = "file"
    FOLDER = "folder"
