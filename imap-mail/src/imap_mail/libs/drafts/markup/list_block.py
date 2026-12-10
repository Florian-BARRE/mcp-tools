# ====== Code Summary ======
# ListBlock: a bullet or numbered list, with its sub-lists, from its items in order with the depth
# of each. A numbered list keeps the number it starts at.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

# ====== Local Project Imports ======
from ..draft_style import DraftStyle
from .inline_markup import InlineMarkup
from .markup_block import BLOCK_GAP_PX, MarkupBlock
from .text_blocks import CodeBlock

# ====== Constants ======
_INDENT_PX: Final[int] = 24


@dataclass
class ListItem:
    """One item.

    Attributes:
        depth (int): 0 for the list, 1 for a sub-list, and so on.
        number (int | None): Its number in a numbered list; None for a bullet.
        lines (list[str]): Its text, then the lines that continue it.
        continuation (bool): It continues an item, after its text or its sub-list.
        code (CodeBlock | None): The code block it holds, in place of lines.
    """

    depth: int
    number: int | None
    lines: list[str] = field(default_factory=list)
    continuation: bool = False
    code: CodeBlock | None = None


@dataclass
class ListBlock(MarkupBlock):
    """A list and its sub-lists."""

    items: list[ListItem]

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _continued_html(item: ListItem, before: str, style: DraftStyle) -> str:
        """What a continuation adds to its item; a block (list, code) needs no line break."""
        if item.code is not None:
            return item.code.html(style)
        joined = "<br>".join(InlineMarkup.html(line) for line in item.lines)
        return joined if before.endswith(("</ul>", "</ol>", "</table>")) else f"<br>{joined}"

    def _list_html(self, position: int, style: DraftStyle) -> tuple[str, int]:
        """The list starting at `position` (its sub-lists included) and where it ends."""
        first = self.items[position]
        ordered = first.number is not None
        parts: list[str] = []
        while position < len(self.items):
            item = self.items[position]
            if item.depth != first.depth or (item.number is not None) != ordered:
                break
            content = "<br>".join(InlineMarkup.html(line) for line in item.lines)
            position += 1
            while position < len(self.items):
                following = self.items[position]
                if following.depth > item.depth:
                    nested, position = self._list_html(position, style)
                    content += nested
                elif following.continuation and following.depth == item.depth:
                    content += self._continued_html(following, content, style)
                    position += 1
                else:
                    break
            parts.append(f"<li>{content}</li>")
        tag = "ol" if ordered else "ul"
        start = f' start="{first.number}"' if ordered and first.number != 1 else ""
        bottom = BLOCK_GAP_PX if first.depth == 0 else 0
        css = f"margin:0 0 {bottom}px {_INDENT_PX}px;padding:0;"
        return f'<{tag}{start} style="{css}">{"".join(parts)}</{tag}>', position

    # =======================
    #   Public Methods
    # =======================
    def html(self, style: DraftStyle) -> str:
        position = 0
        lists: list[str] = []
        while position < len(self.items):
            rendered, position = self._list_html(position, style)
            lists.append(rendered)
        return "".join(lists)

    def text(self) -> str:
        lines: list[str] = []
        counters: dict[int, int] = {}
        for item in self.items:
            for depth in [depth for depth in counters if depth > item.depth]:
                del counters[depth]
            indent = "   " * item.depth
            if item.continuation:
                held = (
                    item.code.lines
                    if item.code is not None
                    else [InlineMarkup.text(line) for line in item.lines]
                )
                lines.extend(f"{indent}   {line}" for line in held)
                continue
            if item.number is None:
                counters.pop(item.depth, None)
                marker = "-"
            else:
                counters[item.depth] = counters.get(item.depth, item.number - 1) + 1
                marker = f"{counters[item.depth]}."
            first, *others = [InlineMarkup.text(line) for line in item.lines]
            lines.append(f"{indent}{marker} {first}")
            lines.extend(f"{indent}   {other}" for other in others)
        return "\n".join(lines)
