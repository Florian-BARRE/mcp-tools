# ====== Code Summary ======
# LoginBox: an imap-tools box whose LOGIN fails with a given error (a timeout, a socket error, an
# imaplib error), to drive the real opener and ImapMailbox through a failing login.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any


class LoginBox:
    """A box whose LOGIN raises `error`; it records the logout."""

    error: BaseException
    logged_out: bool

    def __init__(self, error: BaseException) -> None:
        self.error = error
        self.logged_out = False

    def login(self, *_args: Any, **_kwargs: Any) -> None:
        """Fail like the server did."""
        raise self.error

    def logout(self) -> None:
        """Record the logout."""
        self.logged_out = True

    def factory(self, *_args: Any) -> LoginBox:
        """A BoxFactory that hands out this box."""
        return self
