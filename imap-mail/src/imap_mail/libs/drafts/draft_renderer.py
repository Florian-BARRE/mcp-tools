# ====== Code Summary ======
# DraftRenderer: turns a draft's content into its two bodies and the images its HTML shows: the
# Markdown of its body rendered (or the client's checked html_body in the HTML part), the signature, the
# quoted original, laid out by DraftLayout, every cid: rewritten to a fresh Content-ID. The checks
# that need no mailbox (HTML refusal list, cid: references) run in `prepare`, before any
# connection; `finish` adds what the mailbox gave (the original quoted).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import RawMessage
from .draft_category import DraftCategory
from .draft_composer import DraftComposer, RelatedImage
from .draft_file import DraftFile
from .draft_layout import DraftLayout
from .html_body_checker import HtmlBodyChecker
from .light_markup_renderer import LightMarkupRenderer
from .rendered_body import RenderedBody
from .reply_quote import ReplyQuote
from .signature import Signature


@dataclass(frozen=True)
class PreparedBody:
    """A draft's body before the mailbox is read.

    Attributes:
        body (RenderedBody): The HTML fragment (cid: rewritten) and the text of the content.
        signature (RenderedBody | None): The signature (cid: rewritten), when one is added.
        related (list[tuple[str, RelatedImage]]): Every image the HTML shows, by Content-ID.
    """

    body: RenderedBody
    signature: RenderedBody | None
    related: list[tuple[str, RelatedImage]] = field(default_factory=list)


class DraftRenderer:
    """Render the bodies of drafts for one mailbox.

    Args:
        markup (LightMarkupRenderer): Renders the Markdown body.
        layout (DraftLayout): Lays the pieces out.
        quoter (ReplyQuote): Quotes an original.
        signature (Signature | None): The mailbox's signature, when it has one.
    """

    _markup: LightMarkupRenderer
    _layout: DraftLayout
    _quoter: ReplyQuote
    _signature: Signature | None

    def __init__(
        self,
        markup: LightMarkupRenderer,
        layout: DraftLayout,
        quoter: ReplyQuote,
        signature: Signature | None,
    ) -> None:
        self._markup = markup
        self._layout = layout
        self._quoter = quoter
        self._signature = signature

    # =======================
    #   Private Methods
    # =======================
    def _signature_part(
        self, wanted: bool, domain: str
    ) -> tuple[RenderedBody | None, list[tuple[str, RelatedImage]]]:
        if not wanted or self._signature is None:
            return None, []
        images = [
            RelatedImage(cid=image.name, filename=image.name, kind=image.kind, data=image.data)
            for image in self._signature.images
        ]
        html, related = DraftComposer.rewrite_cids(self._signature.html, images, domain)
        return RenderedBody(html=html, text=self._signature.text), related

    # =======================
    #   Public Methods
    # =======================
    @property
    def has_signature(self) -> bool:
        """True when the mailbox has a signature."""
        return self._signature is not None

    def prepare(
        self,
        body: str,
        html_body: str | None,
        inline: list[DraftFile],
        signature: bool,
        domain: str,
    ) -> PreparedBody:
        """The checked content of the HTML and text parts, before the mailbox is read.

        Raises:
            Refusal: HTML_REFUSED, INLINE_WITHOUT_HTML, CID_MISSING, CID_UNUSED.
        """
        if html_body is not None:
            # The rebuilt fragment, not the raw one: what is sent is exactly what was checked.
            html_body = HtmlBodyChecker.rebuild(html_body)
            if html_body is None:
                raise Refusal(DraftCategory.HTML_REFUSED)
        images = [
            RelatedImage(
                cid=item.cid or item.filename,
                filename=item.filename,
                kind=item.kind,
                data=item.data,
            )
            for item in inline
        ]
        DraftComposer.check_cids(html_body, images)
        rendered = self._markup.render(body)
        fragment = html_body if html_body is not None else rendered.html
        fragment, related = DraftComposer.rewrite_cids(fragment, images, domain)
        signature_part, signature_related = self._signature_part(signature, domain)
        return PreparedBody(
            body=RenderedBody(html=fragment, text=rendered.text),
            signature=signature_part,
            related=[*related, *signature_related],
        )

    def finish(self, prepared: PreparedBody, original: RawMessage | None) -> RenderedBody:
        """The HTML document and the text body, with the original quoted when given."""
        quote = self._quoter.quote(original) if original is not None else None
        return self._layout.lay_out(prepared.body, prepared.signature, quote)
