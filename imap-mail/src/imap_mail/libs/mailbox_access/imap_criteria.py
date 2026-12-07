# ====== Code Summary ======
# ImapCriteria: turns a checked SearchQuery into an imap-tools search criterion and the charset to
# send it with (US-ASCII when the criterion is ASCII, so servers without SEARCH CHARSET UTF-8 still
# answer; UTF-8 otherwise). imap-tools quotes '"' and '\'; control characters were refused before.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from imap_tools import AND, H

# ====== Local Project Imports ======
from .page_request import SearchQuery

# ====== Constants ======
ALL: Final[str] = "ALL"
ASCII: Final[str] = "US-ASCII"
UTF8: Final[str] = "UTF-8"


class ImapCriteria:
    """Build IMAP search criteria."""

    @staticmethod
    def _arguments(query: SearchQuery) -> dict[str, Any]:
        """imap-tools' AND keywords for the query."""
        found: dict[str, Any] = {}
        pairs = (
            ("from_", query.sender),
            ("to", query.recipient),
            ("subject", query.subject),
            ("text", query.text),
            ("date_gte", query.since),
            ("date_lt", query.before),
            ("seen", query.seen),
            ("flagged", query.flagged),
        )
        for keyword, value in pairs:
            if value is not None:
                found[keyword] = value
        if query.header is not None:
            found["header"] = H(*query.header)
        return found

    @classmethod
    def build(cls, query: SearchQuery) -> tuple[str, str]:
        """The criterion and its charset (`ALL` for an empty query)."""
        if query.is_empty():
            return ALL, ASCII
        criterion = str(AND(**cls._arguments(query)))
        return criterion, ASCII if criterion.isascii() else UTF8
