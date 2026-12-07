# ====== Code Summary ======
# SearchQueryBuilder: turns the search arguments a client gives into a checked SearchQuery: texts
# without control characters and bounded, a header value only with a header name, dates as
# YYYY-MM-DD, read and flagged states as true, false or absent.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from datetime import date
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..addresses import HeaderText
from ..mailbox_access import SearchQuery
from .reading_category import ReadingCategory

# ====== Constants ======
MAX_CRITERION_CHARS: Final[int] = 200
_HEADER_NAME: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9-]{1,64}")


class SearchQueryBuilder:
    """Build checked search queries."""

    @staticmethod
    def _text(value: str | None) -> str | None:
        """A search text, or None when absent or empty."""
        if value is None or value == "":
            return None
        if (
            not isinstance(value, str)
            or len(value) > MAX_CRITERION_CHARS
            or not HeaderText.is_safe(value)
        ):
            raise Refusal(ReadingCategory.BAD_CRITERION)
        return value

    @staticmethod
    def _date(value: str | None) -> date | None:
        if value is None or value == "":
            return None
        try:
            return date.fromisoformat(value)
        except TypeError, ValueError:
            raise Refusal(ReadingCategory.BAD_DATE) from None

    @classmethod
    def _header(cls, name: str | None, value: str) -> tuple[str, str] | None:
        if not name:
            if value:
                raise Refusal(ReadingCategory.VALUE_WITHOUT_HEADER)
            return None
        if not isinstance(name, str) or not _HEADER_NAME.fullmatch(name):
            raise Refusal(ReadingCategory.BAD_CRITERION)
        return name, cls._text(value) or ""

    def build(
        self,
        sender: str | None = None,
        recipient: str | None = None,
        subject: str | None = None,
        text: str | None = None,
        header_name: str | None = None,
        header_value: str = "",
        since: str | None = None,
        before: str | None = None,
        seen: bool | None = None,
        flagged: bool | None = None,
    ) -> SearchQuery:
        """The checked query (may be empty: the caller decides whether that is allowed).

        Raises:
            Refusal: BAD_CRITERION, VALUE_WITHOUT_HEADER, BAD_DATE.
        """
        return SearchQuery(
            sender=self._text(sender),
            recipient=self._text(recipient),
            subject=self._text(subject),
            text=self._text(text),
            header=self._header(header_name, header_value),
            since=self._date(since),
            before=self._date(before),
            seen=seen if isinstance(seen, bool) else None,
            flagged=flagged if isinstance(flagged, bool) else None,
        )
