# ====== Code Summary ======
# DropboxClientFactory: builds the official SDK client of one account from the app's credentials
# and its offline refresh token. Every access token the SDK asks for is narrowed to READ_SCOPES,
# each request has a timeout, and the SDK's own retries stay few and short (none on a 429) so a
# call ends within a calling gateway's timeout.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Third-Party Library Imports ======
import requests
from dropbox import Dropbox

# ====== Constants ======
# The only scopes an access token is ever asked with: Dropbox narrows each new token to them.
READ_SCOPES: Final[list[str]] = ["account_info.read", "files.metadata.read", "files.content.read"]
# Retries of a failed request (5xx, network): the SDK waits at most 2**n seconds between them.
MAX_RETRIES: Final[int] = 2
# No retry on a 429: the SDK would sleep for the delay Dropbox asks, unbounded and outside the
# request timeout; the call is answered `rate_limited` at once and the client tries again later.
RATE_LIMIT_RETRIES: Final[int] = 0


class DropboxClientFactory:
    """Build read-only Dropbox clients.

    Args:
        app_key (str): The Dropbox app's key.
        app_secret (str): The Dropbox app's secret.
        refresh_token (str): The offline refresh token the account owner's authorization gave.
        timeout_s (int): The timeout of each request, in seconds.
        user_agent (str): `dropbox/<version>`.
    """

    _app_key: str
    _app_secret: str
    _refresh_token: str
    _timeout_s: int
    _user_agent: str

    def __init__(
        self, app_key: str, app_secret: str, refresh_token: str, timeout_s: int, user_agent: str
    ) -> None:
        self._app_key = app_key
        self._app_secret = app_secret
        self._refresh_token = refresh_token
        self._timeout_s = timeout_s
        self._user_agent = user_agent

    def __repr__(self) -> str:
        return f"DropboxClientFactory(timeout_s={self._timeout_s})"

    # =======================
    #   Public Methods
    # =======================
    def build(self, session: requests.Session | None = None) -> Dropbox:
        """The SDK client.

        Args:
            session (requests.Session | None): The HTTP session; the SDK's own when None (the
                tests and the smoke image pass one whose transport is a fake Dropbox).

        Returns:
            Dropbox: The client; it refreshes its access token itself.
        """
        return Dropbox(
            session=session,
            oauth2_refresh_token=self._refresh_token,
            app_key=self._app_key,
            app_secret=self._app_secret,
            scope=READ_SCOPES,
            timeout=self._timeout_s,
            max_retries_on_error=MAX_RETRIES,
            max_retries_on_rate_limit=RATE_LIMIT_RETRIES,
            user_agent=self._user_agent,
        )
