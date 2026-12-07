# ====== Code Summary ======
# CursorSeal: binds a Dropbox listing cursor to the canonical folder it lists, with an HMAC keyed by
# this process. The client only ever sees the sealed form; a cursor this process did not seal (a
# forged one, or one from before a restart) is refused, and the folder it names is checked against
# the roots again before it is used.

# ====== Standard Library Imports ======
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..public_models import DropboxCategory

# ====== Constants ======
VERSION: Final[str] = "c1"
MAX_SEALED_LENGTH: Final[int] = 8192
KEY_BYTES: Final[int] = 32
_PARTS: Final[int] = 4


class CursorSeal:
    """Seal and open listing cursors.

    Args:
        key (bytes | None): The HMAC key; a fresh random one when None (cursors die with the
            process).
    """

    _key: bytes

    def __init__(self, key: bytes | None = None) -> None:
        self._key = key or secrets.token_bytes(KEY_BYTES)

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @staticmethod
    def _decode(text: str) -> str:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)).decode("utf-8")

    def _mac(self, body: str) -> str:
        return self._encode(hmac.new(self._key, body.encode("utf-8"), hashlib.sha256).digest())

    # =======================
    #   Public Methods
    # =======================
    def seal(self, folder_lower: str, cursor: str) -> str:
        """The cursor as the client sees it.

        Args:
            folder_lower (str): The canonical folder the cursor lists.
            cursor (str): Dropbox's own cursor.

        Returns:
            str: `c1.<folder>.<cursor>.<mac>`.
        """
        folder = self._encode(folder_lower.encode("utf-8"))
        body = f"{VERSION}.{folder}.{self._encode(cursor.encode('utf-8'))}"
        return f"{body}.{self._mac(body)}"

    def open(self, sealed: str) -> tuple[str, str]:
        """The folder and the Dropbox cursor of a sealed cursor.

        Raises:
            Refusal: BAD_CURSOR if this process did not seal it, or it is malformed.
        """
        # ASCII first: the HMAC comparison of str values accepts ASCII only (else TypeError).
        if not isinstance(sealed, str) or len(sealed) > MAX_SEALED_LENGTH or not sealed.isascii():
            raise Refusal(DropboxCategory.BAD_CURSOR)
        parts = sealed.split(".")
        if len(parts) != _PARTS or parts[0] != VERSION:
            raise Refusal(DropboxCategory.BAD_CURSOR)
        if not hmac.compare_digest(parts[3], self._mac(".".join(parts[:3]))):
            raise Refusal(DropboxCategory.BAD_CURSOR)
        try:
            return self._decode(parts[1]), self._decode(parts[2])
        except binascii.Error, ValueError:
            raise Refusal(DropboxCategory.BAD_CURSOR) from None
