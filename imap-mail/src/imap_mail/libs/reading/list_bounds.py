# ====== Code Summary ======
# ListBounds: checks the paging arguments a client gives a list (limit within the list's range,
# offset from 0, extra header names) before the mailbox is opened.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .reading_category import ReadingCategory

# ====== Constants ======
MAX_EXTRA_HEADERS: Final[int] = 10
_HEADER_NAME: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9-]{1,64}")


class ListBounds:
    """Check paging arguments."""

    @staticmethod
    def limit(value: object, maximum: int) -> int:
        """`value` when 1 ≤ value ≤ maximum.

        Raises:
            Refusal: BAD_LIMIT.
        """
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
            raise Refusal(ReadingCategory.BAD_LIMIT)
        return value

    @staticmethod
    def offset(value: object) -> int:
        """`value` when ≥ 0.

        Raises:
            Refusal: BAD_OFFSET.
        """
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise Refusal(ReadingCategory.BAD_OFFSET)
        return value

    @staticmethod
    def header_names(names: list[str] | None) -> tuple[str, ...]:
        """The extra header names, at most 10, each a plain header name.

        Raises:
            Refusal: TOO_MANY_HEADERS.
        """
        chosen = list(names or [])
        if len(chosen) > MAX_EXTRA_HEADERS or not all(
            isinstance(name, str) and _HEADER_NAME.fullmatch(name) for name in chosen
        ):
            raise Refusal(ReadingCategory.TOO_MANY_HEADERS)
        return tuple(chosen)
