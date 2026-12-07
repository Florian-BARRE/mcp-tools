# ====== Code Summary ======
# HeaderText: the one check of any text that goes into a message header or an IMAP search
# criterion: no control character (CR, LF, NUL...), so a value can never add a header or tear an
# IMAP command apart. HeaderValueError is what every check of this package raises.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from typing import Final

# ====== Constants ======
_CONTROL: Final[re.Pattern[str]] = re.compile(r"[\x00-\x1f\x7f]")


class HeaderValueError(ValueError):
    """A header value or an address was refused. Carries no value: callers map it to a refusal."""


class HeaderText:
    """Check header texts."""

    @staticmethod
    def is_safe(value: str) -> bool:
        """True when `value` holds no control character."""
        return _CONTROL.search(value) is None

    @classmethod
    def checked(cls, value: str) -> str:
        """`value`, unchanged, when safe.

        Raises:
            HeaderValueError: It holds a control character.
        """
        if not cls.is_safe(value):
            raise HeaderValueError("control character in a header value")
        return value
