# ====== Code Summary ======
# SortingTools: the MCP tools that sort the mailbox: move_messages (IMAP MOVE only, the messages
# kept whole), create_folder and rename_folder. No message and no folder is ever deleted, no flag
# or read state changes.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.sorting import FolderCreator, FolderRenamer, MessageMover

# ====== Constants ======
_CHANGE: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False
)


class SortingTools(ToolSet):
    """Register the sorting tools on an MCP server.

    Args:
        mover (MessageMover): Moves messages.
        creator (FolderCreator): Creates folders.
        renamer (FolderRenamer): Renames folders.
    """

    _mover: MessageMover
    _creator: FolderCreator
    _renamer: FolderRenamer

    def __init__(self, mover: MessageMover, creator: FolderCreator, renamer: FolderRenamer) -> None:
        self._mover = mover
        self._creator = creator
        self._renamer = renamer

    # =======================
    #   Public Methods
    # =======================
    def move_messages(self, folder: str, uids: list[str], to_folder: str) -> dict[str, Any]:
        """Move messages to another folder."""
        return self._mover.move(folder, uids, to_folder)

    def create_folder(self, name: str) -> dict[str, Any]:
        """Create a folder."""
        return self._creator.create(name)

    def rename_folder(self, folder: str, new_name: str) -> dict[str, Any]:
        """Rename one folder."""
        return self._renamer.rename(folder, new_name)

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the tools on `mcp`, each through `boundary`."""
        tools = (
            (
                self.move_messages,
                "Move messages (1 to 200 uids of `folder`) into another existing folder "
                "(IMAP MOVE, or on a server without it a proved copy then removal of those uids "
                "only): the messages keep their content and flags; moving back undoes it. Nothing "
                "moves if one uid is missing. Refused into Trash or Junk, on a server with neither "
                "MOVE nor UIDPLUS (move_unsupported), and when a copy cannot be proved or the "
                "originals removed (move_not_confirmed: they stay). uid_map gives each "
                "message's new uid in the target when the server says it, null otherwise: keep "
                "it in your report.",
            ),
            (
                self.create_folder,
                "Create a folder: the full path with the delimiter list_folders reports (e.g. "
                "'Parent/Child'). Refused when the name is taken. There is no tool to delete a "
                "folder.",
            ),
            (
                self.rename_folder,
                "Rename a folder (full path as list_folders gives it, e.g. 'Travail/France "
                "Travail' -> 'Travail/France-Travail'). Its messages and sub-folders move with "
                "it; nothing is lost. Refused for INBOX, the special folders (Trash, Sent, "
                "Drafts, Junk, All mail) and when the new name is taken.",
            ),
        )
        for function, description in tools:
            mcp.tool(name=function.__name__, description=description, annotations=_CHANGE)(
                boundary.wrap(function)
            )
