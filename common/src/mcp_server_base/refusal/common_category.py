# ====== Code Summary ======
# CommonCategory: the refusal reasons that the shared brick itself raises (task folders, local
# files, limits, unexpected failures). A server adds its own reasons in its own RefusalCategory
# subclass.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Local Project Imports ======
from .refusal_category import RefusalCategory


class CommonCategory(RefusalCategory):
    """Why the shared brick refused a call, as the client sees it."""

    BAD_TASK = (
        "bad_task",
        "task is your task id: 1 to 64 letters, digits, '_' or '-'",
    )
    BAD_PATH = (
        "bad_path",
        "a file path is relative to your task folder, without '..', an empty or a hidden part",
    )
    NOT_FOUND = ("not_found", "no such file in your task folder")
    NOT_A_FILE = ("not_a_file", "this path is not a regular file")
    LINKED_FILE = (
        "linked_file",
        "this file has other hard links: copy the file itself into your task folder",
    )
    TOO_LARGE = ("too_large", "the file is larger than this server's limit")
    TOO_MANY_FILES = ("too_many_files", "too many files in one call")
    ALREADY_EXISTS = (
        "already_exists",
        "a different file already has this name in your task folder (nothing is overwritten)",
    )
    DISK_ERROR = ("disk_error", "the local file could not be read or written")
    UNKNOWN_TOOL = ("unknown_tool", "no tool has this name: list the tools again")
    BAD_ARGUMENTS = (
        "bad_arguments",
        "the arguments do not match the tool's input schema: list the tools again",
    )
    INTERNAL_ERROR = ("internal_error", "the server failed unexpectedly; its log has the detail")
