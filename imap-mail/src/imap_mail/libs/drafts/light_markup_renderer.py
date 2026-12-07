# ====== Code Summary ======
# LightMarkupRenderer: renders the closed light markup of a draft's `body` into an HTML fragment
# and a clean text, from the same parse. A blank line separates blocks; inside a block, runs of
# lines become a paragraph (lines joined by <br>), a bullet list (`- ` or `* `), a numbered list
# (`1. ` or `1) `) or a quote (`> `, a bordered one-cell table, as Outlook draws it). Inline:
# **bold**, *italic*, [text](https://… | mailto:…).
# Every text is HTML-escaped before markup is applied, so nothing the client writes becomes a tag.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
import re
from enum import Enum
from typing import Final

# ====== Local Project Imports ======
from .rendered_body import RenderedBody

# ====== Constants ======
_BULLET: Final[re.Pattern[str]] = re.compile(r"^\s*[-*]\s+(.*)$")
_NUMBERED: Final[re.Pattern[str]] = re.compile(r"^\s*\d{1,3}[.)]\s+(.*)$")
_QUOTE: Final[re.Pattern[str]] = re.compile(r"^\s*>\s?(.*)$")
# Applied to escaped text: '&amp;' may appear inside a URL, '"' never does (escaped to &quot;).
_LINK: Final[re.Pattern[str]] = re.compile(r"\[([^\]\n]+)\]\(((?:https?://|mailto:)[^\s)<>]+)\)")
_BOLD: Final[re.Pattern[str]] = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC: Final[re.Pattern[str]] = re.compile(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])")
# Outlook-safe inline styles: pixels only; a list indents with its margin (Outlook ignores the
# padding of a list); a quote is a one-cell table with a left border (Outlook draws no border on
# a blockquote).
_P_STYLE: Final[str] = "margin:0 0 14px 0;"
_LIST_STYLE: Final[str] = "margin:0 0 14px 24px;padding:0;"
_QUOTE_TABLE: Final[str] = (
    '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
    'style="border-collapse:collapse;margin:0 0 14px 0;"><tr>'
    '<td style="border-left:3px solid #cccccc;padding:0 0 0 12px;color:#555555;">'
)
_QUOTE_END: Final[str] = "</td></tr></table>"
_LINK_STYLE: Final[str] = "color:#1a5fb4;text-decoration:underline;"


class _Kind(Enum):
    """The kind of a run of lines."""

    TEXT = "text"
    BULLET = "bullet"
    NUMBERED = "numbered"
    QUOTE = "quote"


class LightMarkupRenderer:
    """Render the light markup of a draft body."""

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _kind(line: str) -> tuple[_Kind, str]:
        """The kind of one line and its content without the marker."""
        for kind, pattern in (
            (_Kind.BULLET, _BULLET),
            (_Kind.NUMBERED, _NUMBERED),
            (_Kind.QUOTE, _QUOTE),
        ):
            if found := pattern.match(line):
                return kind, found.group(1)
        return _Kind.TEXT, line.strip()

    @staticmethod
    def _runs(block: list[str]) -> list[tuple[_Kind, list[str]]]:
        """Consecutive lines of the same kind, grouped."""
        runs: list[tuple[_Kind, list[str]]] = []
        for line in block:
            kind, content = LightMarkupRenderer._kind(line)
            if runs and runs[-1][0] is kind:
                runs[-1][1].append(content)
            else:
                runs.append((kind, [content]))
        return runs

    @staticmethod
    def _inline_html(text: str) -> str:
        escaped = html.escape(text, quote=True)
        escaped = _LINK.sub(
            lambda m: f'<a href="{m.group(2)}" style="{_LINK_STYLE}">{m.group(1)}</a>', escaped
        )
        escaped = _BOLD.sub(r"<strong>\1</strong>", escaped)
        return _ITALIC.sub(r"<em>\1</em>", escaped)

    @staticmethod
    def _inline_text(text: str) -> str:
        text = _LINK.sub(lambda m: f"{m.group(1)} ({m.group(2)})", text)
        text = _BOLD.sub(r"\1", text)
        return _ITALIC.sub(r"\1", text)

    @classmethod
    def _run_html(cls, kind: _Kind, lines: list[str]) -> str:
        if kind is _Kind.BULLET or kind is _Kind.NUMBERED:
            tag = "ul" if kind is _Kind.BULLET else "ol"
            items = "".join(f"<li>{cls._inline_html(line)}</li>" for line in lines)
            return f'<{tag} style="{_LIST_STYLE}">{items}</{tag}>'
        joined = "<br>".join(cls._inline_html(line) for line in lines)
        if kind is _Kind.QUOTE:
            return f"{_QUOTE_TABLE}{joined}{_QUOTE_END}"
        return f'<p style="{_P_STYLE}">{joined}</p>'

    @classmethod
    def _run_text(cls, kind: _Kind, lines: list[str]) -> str:
        if kind is _Kind.BULLET:
            return "\n".join(f"- {cls._inline_text(line)}" for line in lines)
        if kind is _Kind.NUMBERED:
            return "\n".join(
                f"{n}. {cls._inline_text(line)}" for n, line in enumerate(lines, start=1)
            )
        if kind is _Kind.QUOTE:
            return "\n".join(f"> {cls._inline_text(line)}" for line in lines)
        return "\n".join(cls._inline_text(line) for line in lines)

    @staticmethod
    def _blocks(body: str) -> list[list[str]]:
        """The blocks of the body: lines between blank lines."""
        blocks: list[list[str]] = [[]]
        for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if line.strip():
                blocks[-1].append(line)
            elif blocks[-1]:
                blocks.append([])
        return [block for block in blocks if block]

    # =======================
    #   Public Methods
    # =======================
    def render(self, body: str) -> RenderedBody:
        """The HTML fragment and the text of `body`."""
        html_parts: list[str] = []
        text_parts: list[str] = []
        for block in self._blocks(body):
            runs = self._runs(block)
            html_parts.extend(self._run_html(kind, lines) for kind, lines in runs)
            text_parts.append("\n".join(self._run_text(kind, lines) for kind, lines in runs))
        return RenderedBody(html="\n".join(html_parts), text="\n\n".join(text_parts))
