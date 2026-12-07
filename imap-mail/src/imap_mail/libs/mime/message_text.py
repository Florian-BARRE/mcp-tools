# ====== Code Summary ======
# MessageText: parses raw RFC 822 bytes into a message object and picks its readable body: the
# plain part, else the HTML part converted to text, else nothing. A part that cannot be decoded is
# read with replacement characters rather than failing.

# ====== Standard Library Imports ======
from __future__ import annotations

from email import policy
from email.message import EmailMessage, Message
from email.parser import BytesParser
from typing import Final, cast

# ====== Local Project Imports ======
from .html_text_converter import HtmlTextConverter

# ====== Constants ======
TEXT_SOURCE: Final[str] = "text"
HTML_SOURCE: Final[str] = "html_converted"


class MessageText:
    """Read the text of messages."""

    @staticmethod
    def parse(raw: bytes) -> EmailMessage:
        """The message object of raw RFC 822 bytes."""
        # policy.default always builds an EmailMessage.
        return cast(EmailMessage, BytesParser(policy=policy.default).parsebytes(raw))

    @staticmethod
    def decoded(part: Message) -> str:
        """The text of a part; undecodable bytes become replacement characters."""
        try:
            content = part.get_content()  # type: ignore[attr-defined]
            return content if isinstance(content, str) else ""
        except LookupError, ValueError, AttributeError:
            payload = part.get_payload(decode=True)
            return payload.decode("utf-8", "replace") if isinstance(payload, bytes) else ""

    @classmethod
    def body(cls, message: EmailMessage) -> tuple[str, str]:
        """(source, text): the plain body, else the HTML body converted, else empty."""
        plain = message.get_body(preferencelist=("plain",))
        text = cls.decoded(plain) if plain is not None else ""
        if text.strip():
            return TEXT_SOURCE, text
        html = message.get_body(preferencelist=("html",))
        if html is not None:
            return HTML_SOURCE, HtmlTextConverter.convert(cls.decoded(html))
        return TEXT_SOURCE, text
