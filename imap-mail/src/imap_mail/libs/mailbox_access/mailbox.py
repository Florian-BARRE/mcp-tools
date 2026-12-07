# ====== Code Summary ======
# Mailbox: the contract of a mailbox this server works on. Each call opens one session (a fresh
# connection), used and closed within the call.

# ====== Standard Library Imports ======
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager

# ====== Local Project Imports ======
from .mailbox_session import MailboxSession


class Mailbox(ABC):
    """A mailbox: opens sessions on it."""

    @abstractmethod
    def open(self) -> AbstractContextManager[MailboxSession]:
        """A new session, closed when the block ends.

        Raises:
            Refusal: MAILBOX_UNAVAILABLE (unreachable server, refused login).
        """
