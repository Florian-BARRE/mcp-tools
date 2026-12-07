# ====== Code Summary ======
# ImapMailbox: the real mailbox, one connection per call opened by VerifiedImapOpener (TLS with
# the certificate and host name checked, a timeout on every socket operation). Any failure while
# connecting, logging in, selecting or running a command (socket, TLS, timeout, imaplib,
# imap-tools) becomes MAILBOX_UNAVAILABLE: the server's own text never reaches the client nor the
# log, only the error's type does.

# ====== Standard Library Imports ======
from __future__ import annotations

import imaplib
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Any

# ====== Third-Party Library Imports ======
from imap_tools.errors import ImapToolsError
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .imap_session import ImapSession
from .mailbox import Mailbox
from .mailbox_account import MailboxAccount
from .mailbox_category import MailboxCategory
from .mailbox_session import MailboxSession
from .verified_imap_opener import VerifiedImapOpener

# Opens a logged-in imap-tools MailBox for an account (VerifiedImapOpener; a double in tests).
MailboxOpener = Callable[[MailboxAccount], AbstractContextManager[Any]]

# Every failure of the connection or of a command: OSError covers sockets, TLS and timeouts.
_UNAVAILABLE = (ImapToolsError, imaplib.IMAP4.error, OSError)


class ImapMailbox(Mailbox, LoggerClass):
    """One IMAP account.

    Args:
        account (MailboxAccount): The account, built from the checked settings.
        max_message_bytes (int): The largest message fetched whole.
        opener (MailboxOpener | None): Opens the connection (VerifiedImapOpener by default).
    """

    _account: MailboxAccount
    _max_message_bytes: int
    _opener: MailboxOpener

    def __init__(
        self,
        account: MailboxAccount,
        max_message_bytes: int,
        opener: MailboxOpener | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._account = account
        self._max_message_bytes = max_message_bytes
        self._opener = opener or VerifiedImapOpener()

    @contextmanager
    def _session(self) -> Iterator[MailboxSession]:
        try:
            with self._opener(self._account) as box:
                yield ImapSession(box, self._max_message_bytes)
        except _UNAVAILABLE as err:
            self.logger.warning(f"IMAP call failed (error={type(err).__name__})")
            raise Refusal(MailboxCategory.MAILBOX_UNAVAILABLE) from None

    def open(self) -> AbstractContextManager[MailboxSession]:
        """A new IMAP session."""
        return self._session()
