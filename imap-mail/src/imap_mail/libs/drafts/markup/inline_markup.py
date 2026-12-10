# ====== Code Summary ======
# InlineMarkup: the marks inside one line: `code`, [text](link), ![alt](link) (shown as a link:
# nothing remote is ever loaded), <link>, **bold**, *italic*, ~~struck~~ and backslash escapes.
# Every text is HTML-escaped before a mark is applied, so nothing the client writes becomes a tag.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
import re
from collections.abc import Callable
from typing import Final

# ====== Constants ======
# What is set aside before the marks are read, so that no mark applies inside it: an escaped
# punctuation sign, then a code span.
_ASIDE: Final[re.Pattern[str]] = re.compile(r"\\([\\`*_~\[\]()#+\-.!|>])|`([^`\n]+)`")
_PLACEHOLDER: Final[re.Pattern[str]] = re.compile("\x00(\\d+)\x00")
# Applied to escaped or raw text: '"' never appears in an escaped URL (it is &quot;).
_URL: Final[str] = r"(?:https?://|mailto:)[^\s)<>]+"
_LINK: Final[re.Pattern[str]] = re.compile(rf"!?\[([^\]\n]*)\]\(({_URL})\)")
_AUTOLINK_HTML: Final[re.Pattern[str]] = re.compile(r"&lt;((?:https?://|mailto:)\S+?)&gt;")
_AUTOLINK_TEXT: Final[re.Pattern[str]] = re.compile(rf"<({_URL})>")
_BOLD: Final[re.Pattern[str]] = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC: Final[re.Pattern[str]] = re.compile(r"(?<![*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])")
_STRUCK: Final[re.Pattern[str]] = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_LINK_STYLE: Final[str] = "color:#1a5fb4;text-decoration:underline;"
_CODE_STYLE: Final[str] = "font-family:Consolas,'Courier New',monospace;background-color:#f2f2f2;"


class InlineMarkup:
    """Render the marks of one line."""

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _set_aside(text: str) -> tuple[str, list[tuple[bool, str]]]:
        """The text with its escapes and code spans replaced, and what each replaced."""
        kept: list[tuple[bool, str]] = []

        def keep(found: re.Match[str]) -> str:
            escaped, code = found.group(1), found.group(2)
            kept.append((code is not None, code if code is not None else escaped))
            return f"\x00{len(kept) - 1}\x00"

        return _ASIDE.sub(keep, text.replace("\x00", "")), kept

    @staticmethod
    def _put_back(
        text: str, kept: list[tuple[bool, str]], shown: Callable[[bool, str], str]
    ) -> str:
        return _PLACEHOLDER.sub(lambda m: shown(*kept[int(m.group(1))]), text)

    @staticmethod
    def _shown_html(is_code: bool, value: str) -> str:
        escaped = html.escape(value, quote=True)
        return f'<span style="{_CODE_STYLE}">{escaped}</span>' if is_code else escaped

    @staticmethod
    def _anchor(url: str, label: str) -> str:
        return f'<a href="{url}" style="{_LINK_STYLE}">{label}</a>'

    @staticmethod
    def _text_link(found: re.Match[str]) -> str:
        label, url = found.group(1), found.group(2)
        return f"{label} ({url})" if label else url

    # =======================
    #   Public Methods
    # =======================
    @classmethod
    def html(cls, text: str) -> str:
        """The HTML of one line."""
        text, kept = cls._set_aside(text)
        escaped = html.escape(text, quote=True)
        escaped = _LINK.sub(lambda m: cls._anchor(m.group(2), m.group(1) or m.group(2)), escaped)
        escaped = _AUTOLINK_HTML.sub(lambda m: cls._anchor(m.group(1), m.group(1)), escaped)
        escaped = _BOLD.sub(r"<strong>\1</strong>", escaped)
        escaped = _ITALIC.sub(r"<em>\1</em>", escaped)
        escaped = _STRUCK.sub(r"<s>\1</s>", escaped)
        return cls._put_back(escaped, kept, cls._shown_html)

    @classmethod
    def text(cls, text: str) -> str:
        """The plain text of one line."""
        text, kept = cls._set_aside(text)
        text = _LINK.sub(cls._text_link, text)
        text = _AUTOLINK_TEXT.sub(r"\1", text)
        text = _BOLD.sub(r"\1", text)
        text = _ITALIC.sub(r"\1", text)
        text = _STRUCK.sub(r"\1", text)
        return cls._put_back(text, kept, lambda _is_code, value: value)
