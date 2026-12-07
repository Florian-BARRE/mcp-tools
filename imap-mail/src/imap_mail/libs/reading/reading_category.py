# ====== Code Summary ======
# ReadingCategory: the refusal reasons of the reading tools (bounds of a list, search criteria),
# added to the shared ones and the mailbox's. Labels are fixed: they never quote what was sent.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class ReadingCategory(RefusalCategory):
    """Why a reading tool refused, as the client sees it."""

    BAD_LIMIT = ("bad_limit", "limit is out of its range (see the tool's description)")
    BAD_OFFSET = ("bad_offset", "offset is a number from 0")
    BAD_BODY_SIZE = ("bad_body_size", "max_body_chars is 1 to 100000 and body_offset from 0")
    BAD_DATE = ("bad_date", "a date is YYYY-MM-DD")
    NO_CRITERION = (
        "no_criterion",
        "give at least one search criterion (list_messages browses a folder)",
    )
    BAD_CRITERION = (
        "bad_criterion",
        "a search text or header holds a control character, or is longer than 200 characters",
    )
    VALUE_WITHOUT_HEADER = ("value_without_header", "header_value needs header_name")
    TOO_MANY_HEADERS = (
        "too_many_headers",
        "extra_headers holds at most 10 header names, each letters, digits and '-'",
    )
    TOO_MANY_FOLDERS = (
        "too_many_folders",
        "this mailbox has more than 500 folders: ask list_folders without counts, then "
        "folder_status per folder",
    )
