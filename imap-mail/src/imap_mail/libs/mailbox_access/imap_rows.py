# ====== Code Summary ======
# ImapRows: reads imap-tools messages (fetched headers only, BODY.PEEK) into the values of the
# contract: MessageRow, MessageSummary, the threading headers of a reply. Missing dates (imap-tools'
# year 1900) become None; header names are matched case-insensitively.

# ====== Standard Library Imports ======
from __future__ import annotations

from datetime import datetime
from typing import Any, Final

# ====== Local Project Imports ======
from .message_row import MessageRow
from .message_summary import MessageSummary

# ====== Constants ======
# imap-tools gives this date to a message without one.
_NO_DATE_YEAR: Final[int] = 1900


class ImapRows:
    """Read imap-tools messages."""

    @staticmethod
    def date(message: Any) -> datetime | None:
        """The message's date, or None when it has none."""
        date = message.date
        return date if date is not None and date.year > _NO_DATE_YEAR else None

    @staticmethod
    def sender(message: Any) -> str:
        """The sender, display name included when there is one."""
        values = getattr(message, "from_values", None)
        return values.full if values else (message.from_ or "")

    @staticmethod
    def header(message: Any, name: str) -> str | None:
        """The first value of a header, stripped; None when absent."""
        values = message.headers.get(name.lower()) or ()
        return values[0].strip() if values else None

    @classmethod
    def row(cls, message: Any, extra_headers: tuple[str, ...]) -> MessageRow:
        """One row of a list."""
        headers: dict[str, list[str]] = {}
        for name in extra_headers:
            values = message.headers.get(name.lower()) or ()
            if values:
                headers[name] = [value.strip() for value in values]
        return MessageRow(
            uid=str(message.uid or ""),
            date=cls.date(message),
            sender=cls.sender(message),
            to=tuple(message.to or ()),
            subject=message.subject or "",
            size=int(message.size_rfc822 or 0),
            flags=frozenset(flag.lower() for flag in message.flags),
            headers=headers,
        )

    @classmethod
    def summary(cls, message: Any) -> MessageSummary:
        """The view of list_flagged."""
        return MessageSummary(
            uid=str(message.uid or ""),
            date=cls.date(message),
            sender=message.from_ or "",
            subject=message.subject or "",
        )

    @classmethod
    def thread(cls, message: Any) -> tuple[str | None, list[str]]:
        """In-Reply-To and References of a reply (RFC 5322 §3.6.4): the parent's Message-ID, and
        the parent's References chain followed by that Message-ID."""
        message_id = cls.header(message, "message-id")
        if not message_id:
            return None, []
        parents = cls.header(message, "references")
        return message_id, [*(parents.split() if parents else []), message_id]
