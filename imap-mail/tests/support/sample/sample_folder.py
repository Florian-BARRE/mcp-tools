# ====== Code Summary ======
# SampleFolder: one folder of the in-memory sample mailbox: its flags and its messages by uid,
# each with its RFC 822 bytes and whether it is flagged. Test and smoke-image code only: never
# part of the installed package nor of the production image.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SampleMessage:
    """One stored message.

    Attributes:
        raw (bytes): The message (RFC 822).
        flagged (bool): Whether it carries the \\Flagged star.
        draft (bool): Whether it was appended as a draft.
        seen (bool): Whether it was read.
        answered (bool): Whether it was answered.
    """

    raw: bytes
    flagged: bool = False
    draft: bool = False
    seen: bool = False
    answered: bool = False

    def flags(self) -> frozenset[str]:
        """Its flags, lower case, as the IMAP session gives them."""
        pairs = (
            ("\\flagged", self.flagged),
            ("\\draft", self.draft),
            ("\\seen", self.seen),
            ("\\answered", self.answered),
        )
        return frozenset(flag for flag, on in pairs if on)


@dataclass
class SampleFolder:
    """One folder.

    Attributes:
        flags (frozenset[str]): Its flags, lower case ("\\drafts").
        messages (dict[str, SampleMessage]): Its messages by uid.
    """

    flags: frozenset[str] = frozenset()
    messages: dict[str, SampleMessage] = field(default_factory=dict)
    uidvalidity: int = 1

    def next_uid(self) -> str:
        """The uid the next appended message gets."""
        return str(max((int(uid) for uid in self.messages), default=0) + 1)
