# ====== Code Summary ======
# MailboxCategory: the refusal reasons of the mailbox access (unreachable server, unknown folder or
# message, a uid that is not one, a server that cannot move safely), added to the shared ones
# (CommonCategory).

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class MailboxCategory(RefusalCategory):
    """Why the mailbox refused a call, as the client sees it."""

    MAILBOX_UNAVAILABLE = (
        "mailbox_unavailable",
        "the mailbox could not be reached or refused the request: try again later",
    )
    BAD_UID = ("bad_uid", "a uid is a number, as list_messages gives it")
    MESSAGE_NOT_FOUND = ("message_not_found", "no message with this uid in this folder")
    MESSAGE_TOO_LARGE = ("message_too_large", "this message is larger than this server reads")
    MOVE_UNSUPPORTED = (
        "move_unsupported",
        "this mail server cannot move messages safely (no IMAP MOVE nor UIDPLUS): nothing was "
        "moved",
    )
    MOVE_NOT_CONFIRMED = (
        "move_not_confirmed",
        "the messages were copied but the originals could not be removed or the copy not proved: "
        "the originals stay in their folder, check both folders before trying again",
    )
    TOO_MANY_RESULTS = (
        "too_many_results",
        "the search matches more than 10000 messages: add a criterion",
    )
    TOO_MANY_FOLDERS = (
        "too_many_folders",
        "the mailbox has more folders than this server lists (1000)",
    )
    DRAFT_PROTECTED = (
        "draft_protected",
        "a draft stays in its folder: drafts are never moved",
    )
    FOLDER_NOT_FOUND = (
        "folder_not_found",
        "no folder with this name: give the full path list_folders shows",
    )
