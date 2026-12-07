# ====== Code Summary ======
# MessageView: the reading view of one fetched message: its headers, its flags, one body text (the
# plain part, else the HTML part converted to text) sliced to the page asked for, and its
# attachments as list_attachments numbers them, never their content nor raw HTML.

# ====== Standard Library Imports ======
from __future__ import annotations

from email.message import EmailMessage
from typing import Any, Final

# ====== Local Project Imports ======
from ..attachments import AttachmentExtractor
from ..mailbox_access import RawMessage
from ..mime import MessageText

# ====== Constants ======
_HEADERS: Final[tuple[tuple[str, str], ...]] = (
    ("message_id", "Message-ID"),
    ("in_reply_to", "In-Reply-To"),
)


class MessageView:
    """Build the reading view of a message.

    Args:
        extractor (AttachmentExtractor): Lists the attachments, numbered as list_attachments does.
    """

    _extractor: AttachmentExtractor

    def __init__(self, extractor: AttachmentExtractor) -> None:
        self._extractor = extractor

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _addresses(message: EmailMessage, name: str) -> list[str]:
        value = message.get(name)
        if value is None:
            return []
        groups = getattr(value, "addresses", None)
        return [str(address) for address in groups] if groups else [str(value)]

    # =======================
    #   Public Methods
    # =======================
    def view(self, message: RawMessage, offset: int, max_chars: int) -> dict[str, Any]:
        """The view of `message`, its body sliced to [offset, offset + max_chars)."""
        parsed = MessageText.parse(message.raw)
        source, text = MessageText.body(parsed)
        end = offset + max_chars
        references = str(parsed.get("References") or "").split()
        attachments = [part.describe() for part in self._extractor.extract(message.raw)]
        view: dict[str, Any] = {
            "folder": message.folder,
            "uid": message.uid,
            "date": message.date.isoformat() if message.date else None,
            "from": str(parsed.get("From") or message.sender),
            "to": self._addresses(parsed, "To"),
            "cc": self._addresses(parsed, "Cc"),
            "reply_to": self._addresses(parsed, "Reply-To"),
            "subject": message.subject,
            "references": references,
            "seen": "\\seen" in message.flags,
            "flagged": "\\flagged" in message.flags,
            "answered": "\\answered" in message.flags,
            "body": {
                "source": source,
                "text": text[offset:end],
                "total_chars": len(text),
                "truncated": end < len(text),
                "next_offset": end if end < len(text) else None,
            },
            "attachment_count": len(attachments),
            "attachments": attachments,
        }
        for key, name in _HEADERS:
            value = parsed.get(name)
            view[key] = str(value).strip() if value is not None else None
        return view
