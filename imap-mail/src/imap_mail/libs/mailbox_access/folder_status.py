# ====== Code Summary ======
# FolderStatus: the counters of one folder as STATUS gives them, without selecting it.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FolderStatus:
    """The counters of one folder.

    Attributes:
        messages (int): Messages in it.
        unseen (int): Messages not read.
        uidnext (int): The uid the next message will get.
        uidvalidity (int): Changes when the folder's uids are renumbered.
    """

    messages: int
    unseen: int
    uidnext: int
    uidvalidity: int

    def describe(self) -> dict[str, int]:
        """The tool's view."""
        return {
            "messages": self.messages,
            "unseen": self.unseen,
            "uidnext": self.uidnext,
            "uidvalidity": self.uidvalidity,
        }
