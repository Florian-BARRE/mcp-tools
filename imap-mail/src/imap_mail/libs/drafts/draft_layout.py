# ====== Code Summary ======
# DraftLayout: assembles a draft's two bodies from their pieces. HTML: the built-in template
# (layout.html), written for Outlook desktop's Word engine as much as for webmails: one table of
# explicit width, a row per piece (the content, the signature, the quoted original), inline styles
# in pixels only (no <style>, no flex or grid, no class). Text: the content, then « -- » and the
# text signature, then the quote. The template is read once; the pieces are already escaped HTML.

# ====== Standard Library Imports ======
from __future__ import annotations

from importlib.resources import files
from string import Template
from typing import Final

# ====== Local Project Imports ======
from .draft_style import DraftStyle
from .rendered_body import RenderedBody

# ====== Constants ======
_TEMPLATE_NAME: Final[str] = "layout.html"
# Space above the signature and the quote, in pixels (Outlook ignores margins on cells).
_GAP_PX: Final[int] = 18
# The standard signature separator of plain-text mail (RFC 3676 §4.3).
_TEXT_SEPARATOR: Final[str] = "-- "


class DraftLayout:
    """Lay out the bodies of a draft.

    Args:
        style (DraftStyle): The mailbox's look.
    """

    _style: DraftStyle
    _template: Template

    def __init__(self, style: DraftStyle) -> None:
        self._style = style
        source = files(__package__).joinpath(_TEMPLATE_NAME).read_text(encoding="utf-8")
        self._template = Template(source)

    def html(self, content: str, signature: str | None, quote: str | None) -> str:
        """The HTML document of a draft."""
        return self._template.substitute(
            width=self._style.max_width_px,
            cell_style=self._style.cell_style(),
            content=content,
            signature=self._row(signature),
            quote=self._row(quote),
        )

    def _row(self, piece: str | None) -> str:
        """One more row of the layout table, or nothing."""
        if not piece:
            return ""
        style = f"padding-top:{_GAP_PX}px;{self._style.cell_style()}"
        return f'<tr>\n<td style="{style}">\n{piece}\n</td>\n</tr>\n'

    @staticmethod
    def text(content: str, signature: str | None, quote: str | None) -> str:
        """The text body of a draft."""
        parts = [content.rstrip()]
        if signature:
            parts.append(f"{_TEXT_SEPARATOR}\n{signature}")
        if quote:
            parts.append(quote)
        return "\n\n".join(parts) + "\n"

    def lay_out(
        self, body: RenderedBody, signature: RenderedBody | None, quote: RenderedBody | None
    ) -> RenderedBody:
        """Both bodies of a draft."""
        return RenderedBody(
            html=self.html(
                body.html, signature.html if signature else None, quote.html if quote else None
            ),
            text=self.text(
                body.text, signature.text if signature else None, quote.text if quote else None
            ),
        )
