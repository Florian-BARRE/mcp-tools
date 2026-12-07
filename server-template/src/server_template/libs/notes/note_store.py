# ====== Code Summary ======
# NoteStore: writes a text note into a task's drop folder and reads one from the task's outbox. It
# shows how a server uses the shared task area: every call names the task, and files never leave its
# folders.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal, TaskDropArea, TaskOutbox, WrittenFile

# ====== Local Project Imports ======
from .note_category import NoteCategory

# ====== Constants ======
NOTE_SUFFIX: Final[str] = ".txt"
NOTES_FOLDER: Final[str] = "notes"


class NoteStore(LoggerClass):
    """The notes of every task.

    Args:
        drop_area (TaskDropArea): Where notes are written.
        outbox (TaskOutbox): Where notes handed by the client are read.
    """

    _drop_area: TaskDropArea
    _outbox: TaskOutbox

    def __init__(self, drop_area: TaskDropArea, outbox: TaskOutbox) -> None:
        LoggerClass.__init__(self)
        self._drop_area = drop_area
        self._outbox = outbox

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _check_name(name: str) -> None:
        """A note's name ends with .txt."""
        if not name.endswith(NOTE_SUFFIX):
            raise Refusal(NoteCategory.NOT_A_NOTE)

    # =======================
    #   Public Methods
    # =======================
    def write(self, task: str, name: str, text: str) -> WrittenFile:
        """Write a new note `notes/<name>` into the task's drop folder (never over another file).

        Args:
            task (str): The client's task id.
            name (str): The note's file name, ending with .txt.
            text (str): The note.

        Returns:
            WrittenFile: The written note.

        Raises:
            Refusal: EMPTY_NOTE, NOT_A_NOTE, or a CommonCategory from the drop area.
        """
        self._check_name(name)
        if not text.strip():
            raise Refusal(NoteCategory.EMPTY_NOTE)
        return self._drop_area.write_new(task, f"{NOTES_FOLDER}/{name}", [text.encode("utf-8")])

    def read(self, task: str, path: str) -> str:
        """Read a note the client put in the task's outbox.

        Args:
            task (str): The client's task id.
            path (str): The note's path under the task's outbox folder, ending with .txt.

        Returns:
            str: The note's text.

        Raises:
            Refusal: NOT_A_NOTE, or a CommonCategory from the outbox.
        """
        self._check_name(path)
        (note,) = self._outbox.read(task, [path])
        try:
            return note.data.decode("utf-8")
        except UnicodeDecodeError:
            raise Refusal(NoteCategory.NOT_A_NOTE) from None
