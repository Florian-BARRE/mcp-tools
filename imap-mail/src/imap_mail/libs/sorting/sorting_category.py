# ====== Code Summary ======
# SortingCategory: the refusal reasons of the sorting tools (move_messages, create_folder,
# rename_folder), added to the shared ones and the mailbox's.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class SortingCategory(RefusalCategory):
    """Why a sorting tool refused, as the client sees it."""

    EMPTY_NAME = ("empty_name", "the folder name must not be empty")
    BAD_FOLDER_NAME = (
        "bad_folder_name",
        "a folder name has no control character, no empty level and at most 200 characters",
    )
    SPECIAL_FOLDER = (
        "special_folder",
        "INBOX and the special folders (Trash, Sent, Drafts, Junk, All mail) cannot be renamed, "
        "and nothing is moved into Trash or Junk",
    )
    FOLDER_EXISTS = ("folder_exists", "a folder already has this name")
    SAME_FOLDER = ("same_folder", "to_folder is the folder the messages are already in")
    BAD_UIDS = ("bad_uids", "uids holds 1 to 200 distinct uids")
