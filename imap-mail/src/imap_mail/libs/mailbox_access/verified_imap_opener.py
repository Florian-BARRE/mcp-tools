# ====== Code Summary ======
# VerifiedImapOpener: connects to the IMAP server over TLS with the server's certificate and host
# name checked, implicit TLS only (no STARTTLS, no plain IMAP), with the account's timeout on
# every socket operation, logs in without selecting a folder and always logs out. A
# certificate that is not trusted stops the connection before LOGIN, so the credentials never
# leave. Every response line is bounded by the client: imaplib refuses a line over
# MAX_RESPONSE_LINE_BYTES (its module-wide `_MAXLINE`, set here explicitly) with an error, and
# literals are bounded by the partial fetches of ImapFetch. It converts nothing itself:
# ImapMailbox turns every failure into one fixed refusal.

# ====== Standard Library Imports ======
from __future__ import annotations

import imaplib
import ssl
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Any, Final

# ====== Third-Party Library Imports ======
from imap_tools import MailBox

# ====== Local Project Imports ======
from .mailbox_account import MailboxAccount

# ====== Constants ======
# The longest response line read (1 MiB, about imaplib's own default): a SEARCH answer of about
# 150 000 uids fits, so a large folder is capped by MAX_SEARCH_RESULTS rather than failing; a
# longer line stops the read with an error (mailbox_unavailable).
MAX_RESPONSE_LINE_BYTES: Final[int] = 1024 * 1024

# Builds the TLS context of one connection (the system's trusted authorities by default).
TlsContextFactory = Callable[[], ssl.SSLContext]
# Builds an imap-tools box: (host, port, timeout, ssl_context) -> box (a double in tests).
BoxFactory = Callable[[str, int, float, ssl.SSLContext], Any]


def _imap_tools_box(host: str, port: int, timeout: float, context: ssl.SSLContext) -> Any:
    return MailBox(host, port, timeout=timeout, ssl_context=context)


class VerifiedImapOpener:
    """Opens a logged-in IMAP box over a checked TLS connection.

    Args:
        context_factory (TlsContextFactory): The TLS context (certificate and host name checked).
        box_factory (BoxFactory): Builds the imap-tools box (imap-tools' `MailBox` by default).
    """

    _context_factory: TlsContextFactory
    _box_factory: BoxFactory

    def __init__(
        self,
        context_factory: TlsContextFactory = ssl.create_default_context,
        box_factory: BoxFactory = _imap_tools_box,
    ) -> None:
        self._context_factory = context_factory
        self._box_factory = box_factory

    # =======================
    #   Private Methods
    # =======================
    def _checked_context(self) -> ssl.SSLContext:
        context = self._context_factory()
        if context.verify_mode is not ssl.CERT_REQUIRED or not context.check_hostname:
            raise ssl.SSLError("the TLS context does not check the server")
        return context

    @contextmanager
    def _open(self, account: MailboxAccount) -> Iterator[Any]:
        # imaplib reads this bound from its module for every line; set it before any is read.
        imaplib._MAXLINE = MAX_RESPONSE_LINE_BYTES  # noqa: SLF001 - imaplib's only line bound
        box = self._box_factory(
            account.host, account.port, account.timeout_seconds, self._checked_context()
        )
        try:
            # No folder selected at login: each operation selects its own (EXAMINE for reads).
            box.login(account.user, account.password, initial_folder=None)
            yield box
        finally:
            try:
                box.logout()
            except Exception:  # noqa: BLE001 - best effort: the interesting error already happened
                pass

    # =======================
    #   Public Methods
    # =======================
    def __call__(self, account: MailboxAccount) -> AbstractContextManager[Any]:
        """A logged-in box for the account, logged out on exit."""
        return self._open(account)
