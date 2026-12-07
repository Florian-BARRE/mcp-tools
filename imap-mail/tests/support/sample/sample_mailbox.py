# ====== Code Summary ======
# SampleMailbox: an offline mailbox held in memory, behind the Mailbox contract: the double of
# the tests and the backend of the smoke image (never the production image, never a real
# mailbox). `with_sample()` holds one flagged message with a text attachment in INBOX and an empty
# Drafts folder; `unavailable=True` refuses every session as an unreachable server does.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from email.message import EmailMessage
from email.policy import SMTP
from typing import Final

# ====== Third-Party Library Imports ======
from imap_mail.libs.mailbox_access import Mailbox, MailboxCategory, MailboxSession
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .sample_folder import SampleFolder, SampleMessage
from .sample_session import SampleSession

# ====== Constants ======
DEFAULT_MAX_MESSAGE_BYTES: Final[int] = 10 * 1024 * 1024
SAMPLE_UID: Final[str] = "1"
SAMPLE_ATTACHMENT: Final[str] = "notes.txt"
SAMPLE_TEXT: Final[str] = "sample attachment"


class SampleMailbox(Mailbox):
    """An in-memory mailbox.

    Args:
        folders (dict[str, SampleFolder]): The folders, by full name.
        max_message_bytes (int): The largest message fetched whole.
        unavailable (bool): Refuse every session (MAILBOX_UNAVAILABLE).
        can_move (bool): Whether the « server » announces MOVE.
    """

    def __init__(
        self,
        folders: dict[str, SampleFolder],
        max_message_bytes: int = DEFAULT_MAX_MESSAGE_BYTES,
        unavailable: bool = False,
        can_move: bool = True,
    ) -> None:
        self.folders = folders
        self.opened = 0
        self._max_message_bytes = max_message_bytes
        self._unavailable = unavailable
        self._can_move = can_move
        # (folder, uid) of every message body read, to prove a refused read never asked for it.
        self.bodies_read: list[tuple[str, str]] = []

    @staticmethod
    def sample_message() -> bytes:
        """The sample message: a short text and one text attachment."""
        message = EmailMessage()
        message["From"] = "Sample Sender <sender@example.com>"
        message["To"] = "owner@example.com"
        message["Subject"] = "Sample report"
        message["Date"] = "Fri, 20 Nov 2026 10:00:00 +0100"
        message["Message-ID"] = "<sample-1@example.com>"
        message.set_content("Hello,\nthe report is attached.\n")
        message.add_attachment(
            SAMPLE_TEXT.encode(), maintype="text", subtype="plain", filename=SAMPLE_ATTACHMENT
        )
        return message.as_bytes(policy=SMTP)

    @classmethod
    def with_sample(cls) -> SampleMailbox:
        """INBOX with the flagged sample message, an empty Drafts and an Archive folder."""
        return cls(
            {
                "INBOX": SampleFolder(
                    messages={SAMPLE_UID: SampleMessage(cls.sample_message(), flagged=True)}
                ),
                "Drafts": SampleFolder(flags=frozenset({"\\drafts"})),
                "Archive": SampleFolder(),
            }
        )

    @contextmanager
    def _session(self) -> Iterator[MailboxSession]:
        self.opened += 1
        if self._unavailable:
            raise Refusal(MailboxCategory.MAILBOX_UNAVAILABLE)
        yield SampleSession(self.folders, self._max_message_bytes, self._can_move, self.bodies_read)

    def open(self) -> AbstractContextManager[MailboxSession]:
        """A session on the in-memory folders."""
        return self._session()
