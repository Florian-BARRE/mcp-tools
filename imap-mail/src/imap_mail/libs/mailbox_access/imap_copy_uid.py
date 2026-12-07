# ====== Code Summary ======
# ImapCopyUid: reads the COPYUID response code of a MOVE (RFC 4315: '<uidvalidity> <source set>
# <destination set>') into a source uid → destination uid map. Sets pair up only within one
# entry; anything that does not parse gives None: the move happened, and no map beats a wrong one.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Sequence
from typing import Final

# ====== Constants ======
# A sequence set is expanded at most to this many uids (a move takes at most 200).
_MAX_EXPANDED: Final[int] = 10_000


class ImapCopyUid:
    """Parse COPYUID data."""

    @staticmethod
    def _expand(sequence_set: str) -> list[str]:
        """'3:5,8' → ['3', '4', '5', '8'] (either order of a range's ends, RFC 3501).

        Raises:
            ValueError: Not a sequence set of numbers, or too large.
        """
        uids: list[str] = []
        for part in sequence_set.split(","):
            first, colon, last = part.partition(":")
            if not first.isdigit() or (colon and not last.isdigit()):
                raise ValueError("not a sequence set")
            low, high = sorted((int(first), int(last))) if colon else (int(first), int(first))
            if high - low + len(uids) >= _MAX_EXPANDED:
                raise ValueError("sequence set too large")
            uids.extend(str(number) for number in range(low, high + 1))
        return uids

    @classmethod
    def parse(cls, data: Sequence[bytes | None] | None) -> dict[str, str] | None:
        """The uid map of COPYUID entries; None when there is none or one does not parse."""
        found: dict[str, str] = {}
        for entry in data or []:
            if entry is None:
                continue
            try:
                _validity, sources, targets = entry.decode("ascii").split()
                pairs = list(zip(cls._expand(sources), cls._expand(targets), strict=True))
            except ValueError, UnicodeDecodeError:
                return None
            found.update(pairs)
        return found or None
