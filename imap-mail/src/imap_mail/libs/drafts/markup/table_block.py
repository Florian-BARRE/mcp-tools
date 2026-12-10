# ====== Code Summary ======
# TableBlock: a Markdown table: a header row, then the rows, bordered cells, each column aligned
# as its separator says. A short row is completed with empty cells, so no cell is ever dropped.
# Each cell carries the font: Outlook's Word engine does not pass it down into a nested table.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

# ====== Local Project Imports ======
from ..draft_style import DraftStyle
from .inline_markup import InlineMarkup
from .markup_block import BLOCK_GAP_PX, MarkupBlock

# ====== Constants ======
_BREAK: Final[re.Pattern[str]] = re.compile(r"<br\s*/?>", re.IGNORECASE)
_CELL_STYLE: Final[str] = "border:1px solid #cccccc;padding:5px 10px;vertical-align:top;"


@dataclass
class TableBlock(MarkupBlock):
    """A table.

    Attributes:
        header (list[str]): The cells of the header row.
        aligns (list[str]): "left", "center" or "right", one per column of the separator.
        rows (list[list[str]]): The cells of each row.
    """

    header: list[str]
    aligns: list[str]
    rows: list[list[str]]

    # =======================
    #   Private Methods
    # =======================
    @property
    def _columns(self) -> int:
        return max(len(row) for row in (self.header, *self.rows))

    def _row_html(self, tag: str, cells: list[str], style: DraftStyle) -> str:
        padded = cells + [""] * (self._columns - len(cells))
        rendered = []
        for column, cell in enumerate(padded):
            align = self.aligns[column] if column < len(self.aligns) else "left"
            extra = "background-color:#f2f2f2;font-weight:bold;" if tag == "th" else ""
            content = "<br>".join(InlineMarkup.html(part) for part in _BREAK.split(cell))
            rendered.append(
                f'<{tag} align="{align}" style="{style.cell_style()}{_CELL_STYLE}'
                f'text-align:{align};{extra}">{content or "&nbsp;"}</{tag}>'
            )
        return f"<tr>{''.join(rendered)}</tr>"

    # =======================
    #   Public Methods
    # =======================
    def html(self, style: DraftStyle) -> str:
        rows = [self._row_html("th", self.header, style)]
        rows.extend(self._row_html("td", row, style) for row in self.rows)
        return (
            '<table cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;margin:0 0 {BLOCK_GAP_PX}px 0;">'
            f"{''.join(rows)}</table>"
        )

    def text(self) -> str:
        return "\n".join(
            " | ".join(InlineMarkup.text(_BREAK.sub(" ", cell)) for cell in row)
            for row in (self.header, *self.rows)
        )
