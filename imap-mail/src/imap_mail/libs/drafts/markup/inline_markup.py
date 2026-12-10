# ====== Code Summary ======
# InlineMarkup: the marks inside one line: `code`, [text](link), ![alt](link) (shown as a link:
# nothing remote is ever loaded), <link>, **bold**, *italic*, ~~struck~~ and backslash escapes.
# Escapes, code spans and links are set aside before the other marks are read: no mark applies
# inside code or an address, and no link holds another. Every text is HTML-escaped.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Final

# ====== Constants ======
# An address, with the pairs of parentheses some hold (Wikipedia); bounded, so that a line full of
# brackets is not rescanned to its end from each of them.
_URL: Final[str] = r"(?:https?://|mailto:)(?:[^\s()<>\x00]|\([^\s()<>\x00]{0,200}\)){1,4000}"
# What is set aside, whichever starts first: an escaped sign (only the ones this markup reads: a
# Windows path keeps its backslashes), a code span, a [link](address) or an <address>.
_ASIDE: Final[re.Pattern[str]] = re.compile(
    r"\\(?P<escaped>[*~`\[\]#|])|`(?P<code>[^`\n]+)`"
    rf"|!?\[(?P<label>[^\]\n]{{0,300}})\]\((?P<url>{_URL})\)|<(?P<auto>{_URL})>"
    r"|(?P<br>(?i:<br\s*/?>))"
)
_PLACEHOLDER: Final[re.Pattern[str]] = re.compile("\x00(\\d+)\x00")
_BOLD: Final[re.Pattern[str]] = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC: Final[re.Pattern[str]] = re.compile(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])")
_STRUCK: Final[re.Pattern[str]] = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_LINK_STYLE: Final[str] = "color:#1a5fb4;text-decoration:underline;"
_CODE_STYLE: Final[str] = "font-family:Consolas,'Courier New',monospace;background-color:#f2f2f2;"


@dataclass(frozen=True)
class _Aside:
    """A piece set aside: its HTML and its text, both final."""

    html: str
    text: str


class InlineMarkup:
    """Render the marks of one line."""

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _keep(kept: list[_Aside], piece: _Aside) -> str:
        kept.append(piece)
        return f"\x00{len(kept) - 1}\x00"

    @staticmethod
    def _marked_html(text: str) -> str:
        escaped = html.escape(text, quote=True)
        escaped = _BOLD.sub(r"<strong>\1</strong>", escaped)
        escaped = _ITALIC.sub(r"<em>\1</em>", escaped)
        return _STRUCK.sub(r"<s>\1</s>", escaped)

    @staticmethod
    def _marked_text(text: str) -> str:
        text = _BOLD.sub(r"\1", text)
        text = _ITALIC.sub(r"\1", text)
        return _STRUCK.sub(r"\1", text)

    @staticmethod
    def _restore(text: str, kept: list[_Aside], as_html: bool) -> str:
        return _PLACEHOLDER.sub(
            lambda m: kept[int(m.group(1))].html if as_html else kept[int(m.group(1))].text, text
        )

    @classmethod
    def _link(cls, label: str, url: str) -> _Aside:
        """A link; its label takes the other marks, never another link."""
        href = html.escape(url, quote=True)
        inner, kept = cls._set_aside(label, links=False)
        shown = cls._restore(cls._marked_html(inner), kept, True) if label else href
        said = cls._restore(cls._marked_text(inner), kept, False)
        anchor = f'<a href="{href}" style="{_LINK_STYLE}">{shown}</a>'
        return _Aside(anchor, f"{said} ({url})" if said else url)

    @classmethod
    def _set_aside(
        cls, line: str, links: bool = True, breaks: bool = False
    ) -> tuple[str, list[_Aside]]:
        """The line with its escapes, code spans and links replaced, and what each replaced."""
        kept: list[_Aside] = []

        def aside(found: re.Match[str]) -> str:
            escaped, code = found["escaped"], found["code"]
            if escaped is not None:
                return cls._keep(kept, _Aside(html.escape(escaped), escaped))
            if code is not None:
                span = f'<span style="{_CODE_STYLE}">{html.escape(code)}</span>'
                return cls._keep(kept, _Aside(span, code))
            if found["br"] is not None:
                return cls._keep(kept, _Aside("<br>", " ")) if breaks else found[0]
            if not links:
                return found[0]
            return cls._keep(kept, cls._link(found["label"] or "", found["url"] or found["auto"]))

        return _ASIDE.sub(aside, line.replace("\x00", "")), kept

    # =======================
    #   Public Methods
    # =======================
    @classmethod
    def html(cls, line: str, breaks: bool = False) -> str:
        """The HTML of one line; with `breaks`, a written <br> breaks it (a table cell)."""
        line, kept = cls._set_aside(line, breaks=breaks)
        return cls._restore(cls._marked_html(line), kept, True)

    @classmethod
    def text(cls, line: str, breaks: bool = False) -> str:
        """The plain text of one line; with `breaks`, a written <br> is a space."""
        line, kept = cls._set_aside(line, breaks=breaks)
        return cls._restore(cls._marked_text(line), kept, False)
