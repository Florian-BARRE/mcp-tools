# ====== Code Summary ======
# The blocks made of lines: a paragraph, a heading, a quote, a code block and a separating rule.
# A quote and a code block are one-cell tables, as Outlook draws a border and a background; a
# heading is a styled paragraph, so that no client puts its own look on it.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Final

# ====== Local Project Imports ======
from ..draft_style import DraftStyle
from .inline_markup import InlineMarkup
from .markup_block import BLOCK_GAP_PX, MarkupBlock

# ====== Constants ======
_P_STYLE: Final[str] = f"margin:0 0 {BLOCK_GAP_PX}px 0;"
# Extra pixels of a heading of level 1 and 2; deeper levels are bold at the text's size.
_HEADING_EXTRA_PX: Final[dict[int, int]] = {1: 5, 2: 3}
_BOX_TABLE: Final[str] = (
    '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
    f'style="border-collapse:collapse;margin:0 0 {BLOCK_GAP_PX}px 0;"><tr>'
)
_BOX_END: Final[str] = "</td></tr></table>"


@dataclass
class Paragraph(MarkupBlock):
    """Lines of text, kept one under the other."""

    lines: list[str]

    def html(self, style: DraftStyle) -> str:
        joined = "<br>".join(InlineMarkup.html(line) for line in self.lines)
        return f'<p style="{_P_STYLE}">{joined}</p>'

    def text(self) -> str:
        return "\n".join(InlineMarkup.text(line) for line in self.lines)


@dataclass
class Heading(MarkupBlock):
    """A title (level 1) or a subtitle."""

    level: int
    title: str

    def html(self, style: DraftStyle) -> str:
        size = style.font_size_px + _HEADING_EXTRA_PX.get(self.level, 0)
        return (
            f'<p style="margin:6px 0 {BLOCK_GAP_PX - 4}px 0;font-size:{size}px;'
            f'line-height:{round(size * 1.4)}px;font-weight:bold;">'
            f"{InlineMarkup.html(self.title)}</p>"
        )

    def text(self) -> str:
        return InlineMarkup.text(self.title)


@dataclass
class Quote(MarkupBlock):
    """Quoted lines."""

    lines: list[str]

    def html(self, style: DraftStyle) -> str:
        joined = "<br>".join(InlineMarkup.html(line) for line in self.lines)
        return (
            f"{_BOX_TABLE}"
            f'<td style="border-left:3px solid #cccccc;padding:0 0 0 12px;color:#555555;">'
            f"{joined}{_BOX_END}"
        )

    def text(self) -> str:
        return "\n".join(f"> {InlineMarkup.text(line)}" for line in self.lines)


@dataclass
class CodeBlock(MarkupBlock):
    """Lines shown as written, in a fixed-width font."""

    lines: list[str]

    def html(self, style: DraftStyle) -> str:
        joined = "<br>".join(
            html.escape(line.expandtabs(4)).replace(" ", "&nbsp;") for line in self.lines
        )
        return (
            f"{_BOX_TABLE}"
            f"<td style=\"font-family:Consolas,'Courier New',monospace;"
            f"font-size:{style.font_size_px - 1}px;background-color:#f2f2f2;"
            f'padding:8px 12px;">{joined}{_BOX_END}'
        )

    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class Rule(MarkupBlock):
    """A line across, between two parts."""

    def html(self, style: DraftStyle) -> str:
        return (
            f'<p style="margin:0 0 {BLOCK_GAP_PX}px 0;border-top:1px solid #cccccc;'
            'font-size:1px;line-height:1px;">&nbsp;</p>'
        )

    def text(self) -> str:
        return "----------"
