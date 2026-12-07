# ====== Code Summary ======
# RawMessage: one message as fetched from the mailbox, its RFC 822 bytes and the headers a tool
# shows.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class RawMessage:
    """One message as fetched.

    Attributes:
        uid (str): Its uid in the folder.
        folder (str): The folder it was read from.
        raw (bytes): The message (RFC 822).
        subject (str): Its subject (untrusted).
        sender (str): Its sender's address (untrusted).
        date (datetime | None): Its date, or None when it has none.
        flags (frozenset[str]): Its flags, lower case ("\\seen"), read without changing them.
    """

    uid: str
    folder: str
    raw: bytes = field(repr=False)
    subject: str
    sender: str
    date: datetime | None
    flags: frozenset[str] = frozenset()
