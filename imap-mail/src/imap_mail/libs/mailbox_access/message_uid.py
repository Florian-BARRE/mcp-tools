# ====== Code Summary ======
# MessageUid: a message uid a client gives, checked as text before any IMAP call (digits only,
# bounded), else BAD_UID.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .mailbox_category import MailboxCategory

# ====== Constants ======
# IMAP uids are 32-bit unsigned numbers: at most 10 digits.
_UID: Final[re.Pattern[str]] = re.compile(r"[0-9]{1,10}")


@dataclass(frozen=True)
class MessageUid:
    """A checked message uid.

    Attributes:
        value (str): The uid (digits).
    """

    value: str

    @classmethod
    def parse(cls, raw: object) -> MessageUid:
        """Check a uid a client gave.

        Raises:
            Refusal: BAD_UID for anything but 1 to 10 digits.
        """
        if not isinstance(raw, str) or not _UID.fullmatch(raw):
            raise Refusal(MailboxCategory.BAD_UID)
        return cls(raw)
