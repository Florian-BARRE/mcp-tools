# ====== Code Summary ======
# FlagCategory: the refusal reasons of list_flagged, added to the shared ones.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class FlagCategory(RefusalCategory):
    """Why list_flagged was refused, as the client sees it."""

    BAD_LIMIT = ("bad_limit", "limit is a whole number from 1 to 500")
    TOO_MANY_FOLDERS = (
        "too_many_folders",
        "more than 200 folders to search: give one folder",
    )
