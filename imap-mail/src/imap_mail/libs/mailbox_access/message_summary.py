# ====== Code Summary ======
# MessageSummary: the headers of one message as a listing shows them (uid, date, sender, subject).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MessageSummary:
    """One message of a listing.

    Attributes:
        uid (str): Its uid in its folder.
        date (datetime | None): Its date, or None when it has none.
        sender (str): Its sender (untrusted).
        subject (str): Its subject (untrusted).
    """

    uid: str
    date: datetime | None
    sender: str
    subject: str

    def describe(self) -> dict[str, object]:
        """The tool's view of the message."""
        return {
            "uid": self.uid,
            "date": self.date.isoformat() if self.date else None,
            "sender": self.sender,
            "subject": self.subject,
        }
