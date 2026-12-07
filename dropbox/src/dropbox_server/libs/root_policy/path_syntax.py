# ====== Code Summary ======
# PathSyntax: what a Dropbox path given by a client or by the settings may look like before
# Dropbox is asked: a leading '/', no empty, '.' or '..' part, no id:, rev: or ns: form, no control
# character, a bounded length. It only filters the request: the access decision is AllowedRoots'.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..public_models import DropboxCategory

# ====== Constants ======
# The account's top folder, as Dropbox names it in its API ('' rather than '/').
ROOT: Final[str] = ""
MAX_PATH_LENGTH: Final[int] = 4096
_DELETE: Final[int] = 127
_FIRST_PRINTABLE: Final[int] = 32


class PathSyntax:
    """Check the shape of a Dropbox path."""

    # =======================
    #   Public Methods
    # =======================
    @staticmethod
    def normalize(path: str) -> str:
        """The path without its trailing '/' ('' or '/' is the account's top: ROOT).

        Args:
            path (str): The path as given.

        Returns:
            str: The normal form.

        Raises:
            Refusal: BAD_PATH if it is not a plain absolute Dropbox path.
        """
        if path in ("", "/"):
            return ROOT
        if (
            not isinstance(path, str)
            or len(path) > MAX_PATH_LENGTH
            or not path.startswith("/")
            or any(ord(char) < _FIRST_PRINTABLE or ord(char) == _DELETE for char in path)
        ):
            raise Refusal(DropboxCategory.BAD_PATH)
        parts = path.rstrip("/").split("/")[1:]
        if any(part in ("", ".", "..") for part in parts):
            raise Refusal(DropboxCategory.BAD_PATH)
        return "/" + "/".join(parts)

    @classmethod
    def is_valid(cls, path: str) -> bool:
        """Whether `path` is a plain absolute Dropbox path (what the settings check uses)."""
        try:
            cls.normalize(path)
        except Refusal:
            return False
        return True
