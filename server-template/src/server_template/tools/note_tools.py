# ====== Code Summary ======
# NoteTools: the MCP tools of server-template, write_note and read_note. A tool parses its
# arguments, calls the library and shapes the answer; the descriptions tell the client where its
# files go.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.notes import NoteStore

# ====== Constants ======
_TASK: Final[str] = (
    "task is your task id (letters, digits, '_' or '-'): every file of this server lives in a "
    "folder of that task only. "
)
_WRITE: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False
)
_READ: Final[ToolAnnotations] = ToolAnnotations(read_only_hint=True)


class NoteTools(ToolSet):
    """Register the note tools on an MCP server.

    Args:
        store (NoteStore): The notes.
        outbox_hint (str): Where a client puts the files it hands over (`<outbox_root>/<task>/`).
    """

    _store: NoteStore
    _outbox_hint: str

    def __init__(self, store: NoteStore, outbox_hint: str) -> None:
        self._store = store
        self._outbox_hint = outbox_hint

    # =======================
    #   Public Methods
    # =======================
    def write_note(self, task: str, name: str, text: str) -> dict[str, object]:
        """Write a new note into the task's drop folder."""
        return self._store.write(task, name, text).describe()

    def read_note(self, task: str, path: str) -> dict[str, object]:
        """Read a note from the task's outbox."""
        return {"path": path, "text": self._store.read(task, path)}

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the two tools on `mcp`, each through `boundary`."""
        mcp.tool(
            name="write_note",
            description=(
                "Write a new text note named name (ending with .txt) into your task's drop folder, "
                "under notes/. Nothing is ever overwritten. " + _TASK
            ),
            annotations=_WRITE,
        )(boundary.wrap(self.write_note))
        mcp.tool(
            name="read_note",
            description=(
                "Read a text note you put in your task's outbox folder "
                f"({self._outbox_hint}/<task>/); path is relative to that folder. " + _TASK
            ),
            annotations=_READ,
        )(boundary.wrap(self.read_note))
