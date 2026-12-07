# ====== Code Summary ======
# SearchQuery: checked search criteria, ready for the IMAP session (every text already checked for
# control characters); PageRequest: which page of which messages of a folder a list wants (order,
# offset, size, extra headers).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class SearchQuery:
    """Search criteria; None means « not a criterion ».

    Attributes:
        sender (str | None): Substring of From.
        recipient (str | None): Substring of To.
        subject (str | None): Substring of Subject.
        text (str | None): Substring of the headers or the body.
        header (tuple[str, str] | None): A header name and a value it holds ("" = present).
        since (date | None): On or after this day.
        before (date | None): Before this day.
        seen (bool | None): Read (True) or not (False).
        flagged (bool | None): Flagged (True) or not (False).
    """

    sender: str | None = None
    recipient: str | None = None
    subject: str | None = None
    text: str | None = None
    header: tuple[str, str] | None = None
    since: date | None = None
    before: date | None = None
    seen: bool | None = None
    flagged: bool | None = None

    def is_empty(self) -> bool:
        """True when no criterion is set (every message matches)."""
        return all(value is None for value in vars(self).values())


@dataclass(frozen=True)
class PageRequest:
    """One page of a folder's messages.

    Attributes:
        query (SearchQuery): Which messages (empty: all).
        offset (int): How many matching messages to skip, in the order asked for.
        limit (int): The most rows returned.
        newest_first (bool): Highest uid first (else oldest first).
        extra_headers (tuple[str, ...]): Headers to copy into each row.
    """

    query: SearchQuery = field(default_factory=SearchQuery)
    offset: int = 0
    limit: int = 20
    newest_first: bool = True
    extra_headers: tuple[str, ...] = ()
