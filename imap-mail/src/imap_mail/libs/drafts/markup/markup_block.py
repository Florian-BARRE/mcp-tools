# ====== Code Summary ======
# MarkupBlock: the contract of one block of a draft's body: it renders itself to an Outlook-safe
# HTML fragment and to plain text.

# ====== Standard Library Imports ======
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Final

# ====== Local Project Imports ======
from ..draft_style import DraftStyle

# ====== Constants ======
# The space under every block, in pixels.
BLOCK_GAP_PX: Final[int] = 14


class MarkupBlock(ABC):
    """One block of a draft's body.

    Attributes:
        after_blank (bool): A blank line came before it in the source.
    """

    after_blank: bool = False

    @abstractmethod
    def html(self, style: DraftStyle) -> str:
        """The HTML fragment of the block, in the mailbox's look."""

    @abstractmethod
    def text(self) -> str:
        """The plain text of the block."""
