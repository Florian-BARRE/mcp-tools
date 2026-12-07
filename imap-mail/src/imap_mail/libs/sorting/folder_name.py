# ====== Code Summary ======
# FolderName: checks a new folder name a client gives (create, rename): not empty, no control
# character, no empty level between delimiters, at most 200 characters.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..addresses import HeaderText
from .sorting_category import SortingCategory

# ====== Constants ======
MAX_FOLDER_NAME_CHARS: Final[int] = 200


class FolderName:
    """Check new folder names."""

    @staticmethod
    def checked(name: object, delimiter: str) -> str:
        """`name` when it is a usable folder name.

        Args:
            name (object): The name the client gave.
            delimiter (str): The mailbox's hierarchy delimiter ("" when flat).

        Raises:
            Refusal: EMPTY_NAME, BAD_FOLDER_NAME.
        """
        if not isinstance(name, str) or not name.strip():
            raise Refusal(SortingCategory.EMPTY_NAME)
        levels = name.split(delimiter) if delimiter else [name]
        if (
            len(name) > MAX_FOLDER_NAME_CHARS
            or not HeaderText.is_safe(name)
            or any(not level.strip() for level in levels)
        ):
            raise Refusal(SortingCategory.BAD_FOLDER_NAME)
        return name
