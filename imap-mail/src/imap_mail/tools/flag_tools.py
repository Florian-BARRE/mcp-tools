# ====== Code Summary ======
# FlagTools: the read-only MCP tool list_flagged (which messages carry the \Flagged star). It
# changes nothing in the mailbox.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.flags import FlagFinder
from .tool_texts import UNTRUSTED, UntrustedAnswer

# ====== Constants ======
_READ: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True
)
_DEFAULT_LIMIT: Final[int] = 200


class FlagTools(ToolSet):
    """Register the flag tool on an MCP server.

    Args:
        finder (FlagFinder): Finds the flagged messages.
    """

    _finder: FlagFinder

    def __init__(self, finder: FlagFinder) -> None:
        self._finder = finder

    # =======================
    #   Public Methods
    # =======================
    def list_flagged(
        self, folder: str | None = None, limit: int = _DEFAULT_LIMIT
    ) -> dict[str, Any]:
        """The flagged messages of one folder, or of every folder."""
        return UntrustedAnswer.mark(self._finder.find(folder, limit))

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the tool on `mcp`, through `boundary`."""
        mcp.tool(
            name="list_flagged",
            description=(
                "List the flagged messages (\\Flagged, the star) of one folder (full path as "
                "list_folders gives it) or, with no folder, of every folder: per folder its count "
                "and, newest first, uid, date, sender and subject of each message (at most `limit` "
                "per folder, 1 to 500; with no folder at most 200 folders and 1000 messages in "
                "all, truncated true when that budget cut the answer). Read only: nothing is "
                "moved, unflagged or marked as read. "
                "Uids are per folder, as move_messages expects them. " + UNTRUSTED
            ),
            annotations=_READ,
        )(boundary.wrap(self.list_flagged))
