# ====== Code Summary ======
# DropboxAccountSettings: the Dropbox side of the settings: the app's credentials and the account's
# refresh token (never shown in a repr), the folders the tools may read and the request timeout.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DropboxAccountSettings:
    """One read-only Dropbox account.

    Attributes:
        app_key (str): The Dropbox app's key.
        app_secret (str): The Dropbox app's secret.
        refresh_token (str): The offline refresh token the account owner's authorization gave.
        allowed_roots (tuple[str, ...]): The folders the tools may read (empty: the whole account).
        timeout_s (int): The timeout of each Dropbox request, in seconds.
    """

    app_key: str = field(repr=False)
    app_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)
    allowed_roots: tuple[str, ...]
    timeout_s: int
