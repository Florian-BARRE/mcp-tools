# ====== Code Summary ======
# DraftComposer: builds the RFC 822 draft from its checked pieces:
#   mixed( alternative( text/plain, related( text/html, inline images, signature images ) ),
#          attachments…, message/rfc822… )
# Python's email package collapses a level holding a single part. The related part names its root
# type (RFC 2387 §3.1); each image gets a random Content-ID in addr-spec form on the sender's
# domain whatever its file name (RFC 2392), and the cid: references of the client's HTML and of the
# signature are rewritten to it, each with its own map (an image named alike in both stays two
# images). Pure: no network, no disk.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
import secrets
from collections.abc import Iterable
from dataclasses import dataclass, field
from email.message import EmailMessage, Message
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .draft_category import DraftCategory
from .file_kind import FileKind
from .rendered_body import RenderedBody

# ====== Constants ======
# The cid: references of an HTML fragment (src="cid:x", url(cid:x), single or double quotes).
CID_REF: Final[re.Pattern[str]] = re.compile(r"\bcid:([^\"'\s)>]+)", re.IGNORECASE)


@dataclass(frozen=True)
class RelatedImage:
    """An image shown by the HTML body.

    Attributes:
        cid (str): The name the fragment uses (`cid:<cid>`).
        filename (str): The name given to the part.
        kind (FileKind): Its type.
        data (bytes): Its content.
    """

    cid: str
    filename: str
    kind: FileKind
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class AttachedFile:
    """A file attached to the draft.

    Attributes:
        filename (str): The name the recipient sees.
        kind (FileKind): Its type.
        data (bytes): Its content.
    """

    filename: str
    kind: FileKind
    data: bytes = field(repr=False)


class DraftComposer:
    """Assemble a draft message."""

    @staticmethod
    def check_cids(fragment: str | None, images: list[RelatedImage]) -> None:
        """Every image is shown by the fragment and every cid: of the fragment has its image.

        Raises:
            Refusal: INLINE_WITHOUT_HTML, CID_MISSING, CID_UNUSED.
        """
        if images and fragment is None:
            raise Refusal(DraftCategory.INLINE_WITHOUT_HTML)
        if fragment is None:
            return
        given = {image.cid for image in images}
        used = set(CID_REF.findall(fragment))
        if used - given:
            raise Refusal(DraftCategory.CID_MISSING)
        if given - used:
            raise Refusal(DraftCategory.CID_UNUSED)

    # =======================
    #   Public Methods
    # =======================
    @staticmethod
    def rewrite_cids(
        fragment: str, images: Iterable[RelatedImage], domain: str
    ) -> tuple[str, list[tuple[str, RelatedImage]]]:
        """`fragment` with each cid: replaced by a fresh Content-ID on `domain`, and (content id,
        image) pairs; a cid: without an image is left as it is (checked before)."""
        chosen = list(images)
        ids = {image.cid: f"{secrets.token_hex(16)}@{domain}" for image in chosen}
        rewritten = CID_REF.sub(lambda ref: f"cid:{ids.get(ref.group(1), ref.group(1))}", fragment)
        return rewritten, [(ids[image.cid], image) for image in chosen]

    def compose(
        self,
        headers: EmailMessage,
        bodies: RenderedBody,
        related: list[tuple[str, RelatedImage]],
        files: list[AttachedFile],
        messages: list[tuple[str, Message]],
    ) -> EmailMessage:
        """The complete draft.

        Args:
            headers (EmailMessage): A message holding the headers only (DraftHeaders).
            bodies (RenderedBody): The full HTML document and text body.
            related (list[tuple[str, RelatedImage]]): Content id and image, for every image the
                HTML already references by that id.
            files (list[AttachedFile]): The attached files.
            messages (list[tuple[str, Message]]): (file name, parsed message) attached as .eml.

        Returns:
            EmailMessage: The draft (`headers`, completed in place).
        """
        message = headers
        message.set_content(bodies.text)
        message.add_alternative(bodies.html, subtype="html")
        html_part = message.get_payload()[1]
        for content_id, image in related:
            html_part.add_related(
                image.data,
                maintype=image.kind.maintype,
                subtype=image.kind.subtype,
                cid=f"<{content_id}>",
                filename=image.filename,
                disposition="inline",
            )
        if related:
            html_part.set_param("type", "text/html")
        for item in files:
            message.add_attachment(
                item.data,
                maintype=item.kind.maintype,
                subtype=item.kind.subtype,
                filename=item.filename,
            )
        for filename, attached in messages:
            message.add_attachment(attached, filename=filename)
        return message
