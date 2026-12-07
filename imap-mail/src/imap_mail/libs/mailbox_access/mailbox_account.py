# ====== Code Summary ======
# MailboxAccount: how to reach one IMAP account (host, implicit-TLS port, login, password, socket
# timeout). Built by the entry point from the checked settings; the password is never shown.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MailboxAccount:
    """One IMAP account.

    Attributes:
        host (str): The IMAP server.
        port (int): Its implicit-TLS port (993).
        user (str): The login.
        password (str): The password (never shown).
        timeout_seconds (float): The limit of every socket operation.
    """

    host: str
    port: int
    user: str
    password: str = field(repr=False)
    timeout_seconds: float = 30.0
