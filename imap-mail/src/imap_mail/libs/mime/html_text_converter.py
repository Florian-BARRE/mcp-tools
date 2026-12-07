# ====== Code Summary ======
# HtmlTextConverter: HTML to readable plain text for an HTML-only mail: block tags become line
# breaks, script and style contents are dropped, and a link's target stays visible next to its
# text, so a reader can see where a link really points. Pure: nothing is fetched or run.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Final

# ====== Constants ======
_BLOCK: Final[frozenset[str]] = frozenset(
    {"p", "div", "br", "li", "ul", "ol", "tr", "table", "blockquote"}
    | {"h1", "h2", "h3", "h4", "h5", "h6"}
)
_SKIP: Final[frozenset[str]] = frozenset({"script", "style", "head", "title", "template"})


class _TextExtractor(HTMLParser):
    """Collects the text of an HTML document."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0
        self._href: str | None = None
        self._link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP:
            self._skip_depth += 1
            return
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._link_text = []
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag == "a":
            text = "".join(self._link_text).strip()
            href = self._href or ""
            self._href = None
            if href and href not in text and not href.startswith("#"):
                self.parts.append(f" ({href})")
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._href is not None:
            self._link_text.append(data)
        self.parts.append(data)


class HtmlTextConverter:
    """Convert HTML to plain text."""

    @staticmethod
    def convert(html: str) -> str:
        """The readable text of `html`, blank lines collapsed."""
        extractor = _TextExtractor()
        extractor.feed(html)
        extractor.close()
        text = "".join(extractor.parts).replace("\xa0", " ")
        lines = [line.strip() for line in text.splitlines()]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
