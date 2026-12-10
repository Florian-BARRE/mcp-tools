# ====== Code Summary ======
# LightMarkupRenderer: renders the Markdown of a draft's `body` into an HTML fragment and a clean
# text, from the same parse: headings, paragraphs, lists and sub-lists, tables, quotes, code,
# rules, bold, italic, struck text and links. Every text is HTML-escaped before a mark is applied,
# so nothing the client writes becomes a tag.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Local Project Imports ======
from .draft_style import DraftStyle
from .markup import BlockParser
from .rendered_body import RenderedBody


class LightMarkupRenderer:
    """Render the Markdown of a draft body.

    Args:
        style (DraftStyle | None): The mailbox's look, for what needs it (headings, tables);
            the default look when not given.
    """

    _style: DraftStyle
    _parser: BlockParser

    def __init__(self, style: DraftStyle | None = None) -> None:
        self._style = style or DraftStyle()
        self._parser = BlockParser()

    # =======================
    #   Public Methods
    # =======================
    def render(self, body: str) -> RenderedBody:
        """The HTML fragment and the text of `body`."""
        blocks = self._parser.parse(body)
        text = "".join(
            ("" if not index else "\n\n" if block.after_blank else "\n") + block.text()
            for index, block in enumerate(blocks)
        )
        return RenderedBody(html="\n".join(block.html(self._style) for block in blocks), text=text)
