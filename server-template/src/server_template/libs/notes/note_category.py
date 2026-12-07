# ====== Code Summary ======
# NoteCategory: the refusal reasons of the notes, added to the shared ones (CommonCategory).

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class NoteCategory(RefusalCategory):
    """Why a note was refused, as the client sees it."""

    EMPTY_NOTE = ("empty_note", "a note needs some text")
    NOT_A_NOTE = ("not_a_note", "a note is a UTF-8 text file whose name ends with .txt")
