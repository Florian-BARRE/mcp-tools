# ====== Code Summary ======
# MessageRow: one message as every list shows it: its uid, headers, size and flags (read,
# flagged, answered, draft), plus the extra headers asked for. RowPage: one page of rows with the
# total the page was cut from.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Final

# ====== Constants ======
# Recipients a row shows; get_message gives them all.
MAX_ROW_RECIPIENTS: Final[int] = 5


@dataclass(frozen=True)
class MessageRow:
    """One message of a list.

    Attributes:
        uid (str): Its uid in its folder.
        date (datetime | None): Its date, None when it has none.
        sender (str): Its sender (untrusted).
        to (tuple[str, ...]): Its first recipients (untrusted).
        subject (str): Its subject (untrusted).
        size (int): Its size in bytes.
        flags (frozenset[str]): Its flags, lower case ("\\seen").
        headers (dict[str, list[str]]): The extra headers asked for (untrusted).
    """

    uid: str
    date: datetime | None
    sender: str
    to: tuple[str, ...]
    subject: str
    size: int
    flags: frozenset[str]
    headers: dict[str, list[str]] = field(default_factory=dict)

    def describe(self, with_headers: bool = False) -> dict[str, object]:
        """The tool's view of the row."""
        view: dict[str, object] = {
            "uid": self.uid,
            "date": self.date.isoformat() if self.date else None,
            "from": self.sender,
            "to": list(self.to[:MAX_ROW_RECIPIENTS]),
            "subject": self.subject,
            "size": self.size,
            "seen": "\\seen" in self.flags,
            "flagged": "\\flagged" in self.flags,
            "answered": "\\answered" in self.flags,
            "draft": "\\draft" in self.flags,
        }
        if with_headers:
            view["headers"] = self.headers
        return view


@dataclass(frozen=True)
class RowPage:
    """One page of a list.

    Attributes:
        total (int): How many messages matched, before the page was cut.
        rows (list[MessageRow]): The page, in the order asked for.
    """

    total: int
    rows: list[MessageRow]
