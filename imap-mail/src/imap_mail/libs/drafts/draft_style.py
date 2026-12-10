# ====== Code Summary ======
# DraftStyle: the look of every draft of a mailbox (font, size, text colour, width), set by the
# settings and checked there, written as Outlook-safe inline styles (pixels, set on each cell);
# the defaults are the proposed layout (Arial 14 px, the reading
# client's own colour, 680 px).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DraftStyle:
    """The layout of a draft.

    Attributes:
        font_family (str): The CSS font list (letters, digits, spaces, commas, quotes, dashes).
        font_size_px (int): The text size in pixels.
        text_color (str): The text colour, `#rrggbb`; empty (the default) leaves it to the
            reading client, which follows its light or dark theme.
        max_width_px (int): The widest the text block gets, in pixels.
    """

    font_family: str = "Arial, Helvetica, sans-serif"
    font_size_px: int = 14
    text_color: str = ""
    max_width_px: int = 680

    @property
    def line_height_px(self) -> int:
        """The line height, in pixels (1.5 times the size, rounded)."""
        return round(self.font_size_px * 1.5)

    def cell_style(self) -> str:
        """The inline style of a table cell holding text. Outlook's Word engine needs the font on
        the cell and a line height in pixels with mso-line-height-rule:exactly."""
        color = f"color:{self.text_color};" if self.text_color else ""
        return (
            f"font-family:{self.font_family};font-size:{self.font_size_px}px;"
            f"line-height:{self.line_height_px}px;mso-line-height-rule:exactly;"
            f"{color}"
        )
