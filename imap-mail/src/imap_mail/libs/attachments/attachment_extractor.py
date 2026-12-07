# ====== Code Summary ======
# AttachmentExtractor: walks a raw message and returns every attachment it carries, decoded, in a
# stable order: plain attachments, inline parts with a file (logos, pasted images), forwarded
# messages (kept as .eml AND opened, so their own attachments are listed too, to a bounded depth)
# and Outlook's winmail.dat, unpacked.

# ====== Standard Library Imports ======
from __future__ import annotations

import mimetypes
from dataclasses import dataclass, field
from email import policy
from email.message import Message
from email.parser import BytesParser
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from .attachment_part import AttachmentPart
from .tnef_unpacker import TnefUnpacker

# ====== Constants ======
# A message forwarded inside a message inside a message...: deep enough for real mail, bounded.
MAX_DEPTH: Final[int] = 5
# Text parts without a file name and not marked as attachments are the body, not attachments.
BODY_TYPES: Final[frozenset[str]] = frozenset({"text/plain", "text/html"})
FORWARDED_TYPE: Final[str] = "message/rfc822"
EML_SUFFIX: Final[str] = ".eml"


@dataclass
class _Found:
    """The attachments collected so far, before they are numbered."""

    items: list[tuple[str, str, bytes, bool, str]] = field(default_factory=list)

    def add(self, name: str, content_type: str, data: bytes, inline: bool, origin: str) -> None:
        self.items.append((name, content_type, data, inline, origin))


class AttachmentExtractor(LoggerClass):
    """Find and decode every attachment of a raw RFC 822 message.

    Args:
        tnef (TnefUnpacker): Opens winmail.dat files.

    Examples:
        >>> parts = AttachmentExtractor(TnefUnpacker()).extract(raw_bytes)
        >>> [p.filename for p in parts]
        ['CR copil.pdf', 'Fwd CR.eml', 'annexe.xlsx']
    """

    _tnef: TnefUnpacker

    def __init__(self, tnef: TnefUnpacker) -> None:
        LoggerClass.__init__(self)
        self._tnef = tnef

    # =======================
    #   Private Methods
    # =======================
    def _walk(self, part: Message, origin: str, found: _Found, depth: int) -> None:
        """Collect the attachments below `part`."""
        content_type = part.get_content_type()
        if content_type == FORWARDED_TYPE:
            self._forwarded(part, origin, found, depth)
            return
        if part.is_multipart():
            for sub in part.get_payload():
                self._walk(sub, origin, found, depth)
            return
        if not self._is_attachment(part):
            return
        payload = part.get_payload(decode=True) or b""
        name = self._filename(part, len(found.items) + 1)
        disposition = part.get_content_disposition()
        inline = disposition == "inline" or (
            disposition is None and part.get("Content-ID") is not None
        )
        if self._tnef.is_tnef(content_type, name):
            files = self._tnef.unpack(payload)
            for item in files:
                found.add(
                    item.filename, item.content_type, item.payload, False, f"{origin} > {name}"
                )
            if files:
                return
        found.add(name, content_type, payload, inline, origin)

    def _forwarded(self, part: Message, origin: str, found: _Found, depth: int) -> None:
        """A message attached to a message: kept whole as .eml, and opened for its attachments."""
        payload = part.get_payload()
        inner = payload[0] if isinstance(payload, list) and payload else payload
        if not isinstance(inner, Message):
            return
        subject = str(inner.get("Subject") or "").strip() or "message"
        name = str(part.get_filename() or f"{subject}{EML_SUFFIX}")
        if not name.lower().endswith(EML_SUFFIX):
            name = f"{name}{EML_SUFFIX}"
        found.add(name, FORWARDED_TYPE, inner.as_bytes(policy=policy.SMTP), False, origin)
        if depth < MAX_DEPTH:
            self._walk(inner, f"{origin} > {name}", found, depth + 1)

    @staticmethod
    def _is_attachment(part: Message) -> bool:
        """True for a leaf part that is a file rather than the message's own text."""
        if part.get_content_disposition() == "attachment" or part.get_filename():
            return True
        return part.get_content_type() not in BODY_TYPES

    @staticmethod
    def _filename(part: Message, position: int) -> str:
        """The part's own name, or one built from its type ("attachment-3.pdf", "inline-2.png")."""
        name = part.get_filename()
        if name:
            return str(name)
        ext = mimetypes.guess_extension(part.get_content_type()) or ".bin"
        stem = "attachment" if part.get_content_disposition() == "attachment" else "inline"
        return f"{stem}-{position}{ext}"

    # =======================
    #   Public Methods
    # =======================
    def extract(self, raw: bytes) -> list[AttachmentPart]:
        """Every attachment of the message, numbered from 1 in document order.

        Args:
            raw (bytes): The message as received (RFC 822).

        Returns:
            list[AttachmentPart]: The attachments; empty when the message has none.
        """
        message = BytesParser(policy=policy.default).parsebytes(raw)
        found = _Found()
        self._walk(message, "message", found, depth=0)
        parts = [
            AttachmentPart(
                index=i,
                filename=name,
                content_type=content_type,
                payload=data,
                inline=inline,
                origin=origin,
            )
            for i, (name, content_type, data, inline, origin) in enumerate(found.items, start=1)
        ]
        self.logger.debug(f"extracted attachments (count={len(parts)})")
        return parts
