# ====== Code Summary ======
# SignatureBuilder: turns the files of a mailbox's signature folder (read by the configuration)
# into a checked Signature: the HTML passes the same refusal list as an html_body, every cid: it
# shows has its image and every image is shown, images are png, jpg or gif by extension and
# content, within their count and size. The text is signature.txt, else derived from the HTML.
# A problem raises SignatureError with a fixed reason, never a file's content.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from typing import Final

# ====== Local Project Imports ======
from ..mime import HtmlTextConverter
from .file_kind import FileKind
from .html_body_checker import HtmlBodyChecker
from .signature import Signature, SignatureImage

# ====== Constants ======
MAX_HTML_CHARS: Final[int] = 20_000
MAX_IMAGES: Final[int] = 5
MAX_IMAGE_BYTES: Final[int] = 200 * 1024
_IMAGE_KINDS: Final[frozenset[FileKind]] = frozenset({FileKind.PNG, FileKind.JPEG, FileKind.GIF})
_CID_REF: Final[re.Pattern[str]] = re.compile(r"\bcid:([^\"'\s)>]+)", re.IGNORECASE)


class SignatureError(ValueError):
    """The signature folder is refused; the message is a fixed reason."""


class SignatureBuilder:
    """Build a checked signature."""

    @staticmethod
    def _image(name: str, data: bytes) -> SignatureImage:
        kind = FileKind.from_name(name)
        if kind not in _IMAGE_KINDS or kind is None:
            raise SignatureError("holds a file that is not a png, jpg or gif image")
        if len(data) > MAX_IMAGE_BYTES:
            raise SignatureError("holds an image over 200 KB")
        if not kind.matches(data):
            raise SignatureError("holds an image whose content does not match its extension")
        return SignatureImage(name=name, kind=kind, data=data)

    def build(self, html: str, text: str | None, images: list[tuple[str, bytes]]) -> Signature:
        """The checked signature.

        Args:
            html (str): signature.html.
            text (str | None): signature.txt, when there is one.
            images (list[tuple[str, bytes]]): The other files: (name, content).

        Raises:
            SignatureError: A fixed reason.
        """
        if not html.strip() or len(html) > MAX_HTML_CHARS:
            raise SignatureError("signature.html is empty or over 20000 characters")
        rebuilt = HtmlBodyChecker.rebuild(html)
        if rebuilt is None:
            raise SignatureError("signature.html holds a refused tag, attribute or remote image")
        html = rebuilt
        if len(images) > MAX_IMAGES:
            raise SignatureError("holds more than 5 images")
        checked = tuple(self._image(name, data) for name, data in images)
        shown = set(_CID_REF.findall(html))
        if shown != {image.name for image in checked}:
            raise SignatureError("signature.html and its images do not match (cid:<file name>)")
        plain = text if text is not None and text.strip() else HtmlTextConverter.convert(html)
        return Signature(html=html, text=plain.strip(), images=checked)
