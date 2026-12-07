# ====== Code Summary ======
# ToolSet: the contract of every group of MCP tools. A tool set registers its tools on the MCP
# server, each wrapped by the ToolBoundary it receives, so every tool of every server answers with
# public categories.

# ====== Standard Library Imports ======
from __future__ import annotations

from abc import ABC, abstractmethod

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer

# ====== Internal Project Imports ======
from ..refusal import ToolBoundary


class ToolSet(ABC):
    """A group of tools that registers itself on an MCP server."""

    @abstractmethod
    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the tools on `mcp`, each wrapped by `boundary.wrap`.

        Args:
            mcp (MCPServer): The server to register on.
            boundary (ToolBoundary): The boundary every tool function goes through.
        """
