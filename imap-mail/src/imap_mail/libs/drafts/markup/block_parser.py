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
_HEADING: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
_RULE: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}([-*])(?:\s*\1){2,}\s*$")
_ITEM: Final[re.Pattern[str]] = re.compile(
    r"^(\s*)(?:[-*]|\+(?!\s*\d[\d .()-]{5,})|(\d{1,3})[.)])\s+(.*)$"
)
_QUOTE: Final[re.Pattern[str]] = re.compile(r"^\s*>\s?(.*)$")
_SEPARATOR: Final[re.Pattern[str]] = re.compile(r":?-+:?")
_PIPE: Final[re.Pattern[str]] = re.compile(r"(?<!\\)\|")
# A table wider than this is not one a mail shows: it stays text.
_MAX_COLUMNS: Final[int] = 20
# A list nested deeper is shown at this depth.
_MAX_DEPTH: Final[int] = 5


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
        # An escaped pipe is a pipe of the cell, in a code span too.
        return [cell.strip().replace("\\|", "|") for cell in cells]

    @staticmethod
    def _align(separator: str) -> str:
        if separator.endswith(":"):
            return "center" if separator.startswith(":") else "right"
        return "left"

    @staticmethod
    def _title(raw: str) -> str:
        """A heading's text without the closing signs Markdown allows."""
        title = raw.rstrip()
        bare = title.rstrip("#")
        if bare != title and (not bare or bare[-1].isspace()):
            return bare.rstrip()
        return title

    def _table(self, lines: list[str], start: int) -> tuple[TableBlock, int] | None:
        """The table starting at `start` and the line after it, when one starts there."""
        if start + 1 >= len(lines) or not _PIPE.search(lines[start]):
            return None
        if not _PIPE.search(lines[start + 1]):
            return None
        separators = self._cells(lines[start + 1])
        header = self._cells(lines[start])
        if len(header) != len(separators) or len(header) > _MAX_COLUMNS:
            return None
        if not all(_SEPARATOR.fullmatch(cell) for cell in separators):
            return None
        rows: list[list[str]] = []
        end = start + 2
        while end < len(lines) and self._is_row(lines[end], len(header)):
            rows.append(self._cells(lines[end]))
            end += 1
        return TableBlock(header, [self._align(cell) for cell in separators], rows), end

    def _is_row(self, line: str, columns: int) -> bool:
        """A line with a pipe that starts no other block and is not too wide."""
        if not _PIPE.search(line):
            return False
        if any(other.match(line) for other in (_QUOTE, _HEADING, _FENCE)):
            return False
        width = len(self._cells(line))
        # A dash starting the first of several cells is its content, not a bullet.
        if _ITEM.match(line):
            return columns > 1 and 1 < width <= columns
        return width <= _MAX_COLUMNS

    @staticmethod
    def _closes(line: str, fence: str, indent: int) -> bool:
        """A closing fence is alone on its line, at most three spaces deeper than the opening."""
        bare = line.strip()
        deeper = len(line) - len(line.lstrip()) - indent
        return deeper <= 3 and bare.startswith(fence) and not bare.strip(fence[0])

    @classmethod
    def _code(cls, lines: list[str], start: int, fence: str) -> tuple[CodeBlock, int]:
        """The code block opened at `start`; one never closed runs to the end."""
        end = start + 1
        indent = len(lines[start]) - len(lines[start].lstrip())
        while end < len(lines) and not cls._closes(lines[end], fence, indent):
            end += 1
        return CodeBlock(lines[start + 1 : end]), end + 1

    @staticmethod
    def _goes_on(lines: list[str], start: int, indents: list[int], ordered: bool) -> int | None:
        """After blank lines, where the list goes on: at an indented line or an item of its kind."""
        end = start
        while end < len(lines) and not lines[end].strip():
            end += 1
        if end == len(lines) or _RULE.match(lines[end]):
            return None
        line = lines[end].expandtabs(4)
        if len(line) - len(line.lstrip()) > indents[0]:
            return end
        found = _ITEM.match(line)
        return end if found and (found.group(2) is not None) == ordered else None

    @classmethod
    def _list(cls, lines: list[str], start: int) -> tuple[ListBlock, int]:
        """The list starting at `start`: its items, sub-items, continuation lines and code."""
        items: list[ListItem] = []
        indents: list[int] = []
        end = start
        while end < len(lines) and not _RULE.match(lines[end]):
            line = lines[end].expandtabs(4)
            if not line.strip():
                after = cls._goes_on(lines, end, indents, items[0].number is not None)
                if after is None:
                    break
                end = after
                continue
            indent = len(line) - len(line.lstrip())
            fence = _FENCE.match(line)
            if found := _ITEM.match(line):
                while indents and indent < indents[-1]:
                    indents.pop()
                if not indents or indent > indents[-1]:
                    indents.append(indent)
                number = int(found.group(2)) if found.group(2) else None
                depth = min(len(indents) - 1, _MAX_DEPTH)
                items.append(ListItem(depth, number, [found.group(3)]))
                end += 1
                continue
            if indent <= indents[0]:
                break
            # It continues the deepest item indented less than it.
            while indent <= indents[-1]:
                indents.pop()
            depth = min(len(indents) - 1, _MAX_DEPTH)
            if fence:
                code, end = cls._code(lines, end, fence.group(1))
                code.lines = [
                    row[min(indent, len(row) - len(row.lstrip())) :] for row in code.lines
                ]
                items.append(ListItem(depth, None, continuation=True, code=code))
                continue
            if items[-1].depth == depth and items[-1].code is None:
                items[-1].lines.append(line.strip())
            else:
                items.append(ListItem(depth, None, [line.strip()], continuation=True))
            end += 1
        return ListBlock(items), end

    def _special(self, lines: list[str], start: int) -> tuple[MarkupBlock, int] | None:
        """The block other than a paragraph that starts at `start`, if any."""
        line = lines[start]
        if fence := _FENCE.match(line):
            return self._code(lines, start, fence.group(1))
        if heading := _HEADING.match(line):
            return Heading(len(heading.group(1)), self._title(heading.group(2))), start + 1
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
