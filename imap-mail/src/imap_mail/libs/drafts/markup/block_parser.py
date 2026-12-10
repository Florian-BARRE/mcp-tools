# ====== Code Summary ======
# BlockParser: cuts a draft's Markdown body into its blocks, line by line: fenced code, headings,
# rules, tables, lists (nested by indentation, continued by indented lines), quotes, and
# paragraphs for everything else. A blank line ends a block.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from typing import Final

# ====== Local Project Imports ======
from .list_block import ListBlock, ListItem
from .markup_block import MarkupBlock
from .table_block import TableBlock
from .text_blocks import CodeBlock, Heading, Paragraph, Quote, Rule

# ====== Constants ======
_FENCE: Final[re.Pattern[str]] = re.compile(r"^\s*(`{3,}|~{3,})[^`]*$")
_HEADING: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_RULE: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
_ITEM: Final[re.Pattern[str]] = re.compile(r"^(\s*)(?:[-*+]|(\d{1,3})[.)])\s+(.*)$")
_QUOTE: Final[re.Pattern[str]] = re.compile(r"^\s*(?:>\s?)+(.*)$")
_SEPARATOR: Final[re.Pattern[str]] = re.compile(r":?-+:?")
_PIPE: Final[re.Pattern[str]] = re.compile(r"(?<!\\)\|")
# A table wider than this is not one a mail shows: it stays text.
_MAX_COLUMNS: Final[int] = 20


class BlockParser:
    """Cut a Markdown body into blocks."""

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _cells(line: str) -> list[str]:
        """The cells of a table line, without the pipes around it."""
        cells = _PIPE.split(line.strip())
        if len(cells) > 1 and not cells[0]:
            cells = cells[1:]
        if len(cells) > 1 and not cells[-1]:
            cells = cells[:-1]
        return [cell.strip() for cell in cells]

    @staticmethod
    def _align(separator: str) -> str:
        if separator.endswith(":"):
            return "center" if separator.startswith(":") else "right"
        return "left"

    def _table(self, lines: list[str], start: int) -> tuple[TableBlock, int] | None:
        """The table starting at `start` and the line after it, when one starts there."""
        if start + 1 >= len(lines) or not _PIPE.search(lines[start]):
            return None
        if not _PIPE.search(lines[start + 1]):
            return None
        separators = self._cells(lines[start + 1])
        header = self._cells(lines[start])
        if not all(_SEPARATOR.fullmatch(cell) for cell in separators):
            return None
        rows: list[list[str]] = []
        end = start + 2
        while end < len(lines) and lines[end].strip() and _PIPE.search(lines[end]):
            rows.append(self._cells(lines[end]))
            end += 1
        if max(len(row) for row in (header, *rows)) > _MAX_COLUMNS:
            return None
        return TableBlock(header, [self._align(cell) for cell in separators], rows), end

    @staticmethod
    def _code(lines: list[str], start: int, fence: str) -> tuple[CodeBlock, int]:
        """The code block opened at `start`; one never closed runs to the end."""
        end = start + 1
        while end < len(lines) and not lines[end].strip().startswith(fence):
            end += 1
        return CodeBlock(lines[start + 1 : end]), end + 1

    @staticmethod
    def _list(lines: list[str], start: int) -> tuple[ListBlock, int]:
        """The list starting at `start`: its items, sub-items and continuation lines."""
        items: list[ListItem] = []
        indents: list[int] = []
        end = start
        while end < len(lines) and lines[end].strip() and not _RULE.match(lines[end]):
            line = lines[end].expandtabs(4)
            if found := _ITEM.match(line):
                indent = len(found.group(1))
                while indents and indent < indents[-1]:
                    indents.pop()
                if not indents or indent > indents[-1]:
                    indents.append(indent)
                number = int(found.group(2)) if found.group(2) else None
                items.append(ListItem(len(indents) - 1, number, [found.group(3)]))
            elif line[0].isspace() and not _FENCE.match(line):
                items[-1].lines.append(line.strip())
            else:
                break
            end += 1
        return ListBlock(items), end

    def _special(self, lines: list[str], start: int) -> tuple[MarkupBlock, int] | None:
        """The block other than a paragraph that starts at `start`, if any."""
        line = lines[start]
        if fence := _FENCE.match(line):
            return self._code(lines, start, fence.group(1))
        if heading := _HEADING.match(line):
            return Heading(len(heading.group(1)), heading.group(2)), start + 1
        if _RULE.match(line):
            return Rule(), start + 1
        if table := self._table(lines, start):
            return table
        if _ITEM.match(line):
            return self._list(lines, start)
        if _QUOTE.match(line):
            end = start
            quoted: list[str] = []
            while end < len(lines) and (found := _QUOTE.match(lines[end])):
                quoted.append(found.group(1))
                end += 1
            return Quote(quoted), end
        return None

    # =======================
    #   Public Methods
    # =======================
    def parse(self, body: str) -> list[MarkupBlock]:
        """The blocks of `body`, in order."""
        lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        blocks: list[MarkupBlock] = []
        paragraph: Paragraph | None = None
        blank = False
        position = 0
        while position < len(lines):
            if not lines[position].strip():
                paragraph, blank = None, True
                position += 1
                continue
            special = self._special(lines, position)
            if special is None and paragraph is not None:
                paragraph.lines.append(lines[position].strip())
                position += 1
                continue
            if special is None:
                paragraph = Paragraph([lines[position].strip()])
                block, position = paragraph, position + 1
            else:
                paragraph = None
                block, position = special
            block.after_blank, blank = blank, False
            blocks.append(block)
        return blocks
