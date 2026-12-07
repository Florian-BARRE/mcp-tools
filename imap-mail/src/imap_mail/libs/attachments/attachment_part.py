# ====== Code Summary ======
# AttachmentPart: one attachment found in a message, decoded, with where it was found.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AttachmentPart:
    """One attachment of a message, decoded.

    Attributes:
        index (int): Its position in the message's attachment list, from 1; stable for a message.
        filename (str): The name the sender gave it (decoded, untrusted), or one from its type.
        content_type (str): Its MIME type, e.g. "application/pdf".
        payload (bytes): Its decoded content.
        inline (bool): True for a part shown inside the body (a logo, a signature image).
        origin (str): Where it was found: "message", or the chain of containers it came out of,
            e.g. "message > Fwd CR copil.eml" or "message > winmail.dat".
    """

    index: int
    filename: str
    content_type: str
    payload: bytes = field(repr=False)
    inline: bool
    origin: str

    @property
    def size(self) -> int:
        """The decoded size in bytes."""
        return len(self.payload)

    def describe(self) -> dict[str, object]:
        """The listing view: everything but the content."""
        return {
            "index": self.index,
            "filename": self.filename,
            "content_type": self.content_type,
            "size": self.size,
            "inline": self.inline,
            "origin": self.origin,
        }
