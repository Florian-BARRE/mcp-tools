# ====== Code Summary ======
# GuardedMCPServer: the MCP server of every server, with fixed answers for the two tool-call
# failures the SDK words with the caller's values: an unknown tool name (`unknown_tool`) and
# arguments that fail the tool's input schema (`bad_arguments`, the pydantic text quotes the value).
# Refusals raised by a tool (through ToolBoundary) keep their category and label. The SDK wraps a
# tool's own ToolError in another ToolError caused by it, and an argument validation in a ToolError
# caused by the pydantic error: so a ToolError caused by anything but a ToolError is the validation
# (pydantic is not a dependency of this package, the type is not named).

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError

# ====== Internal Project Imports ======
from ..refusal import CommonCategory, Refusal


class GuardedMCPServer(MCPServer):
    """MCPServer whose tool-call errors never repeat the caller's values."""

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        """Call a tool; an unknown name or invalid arguments get a fixed refusal text.

        Raises:
            ToolError: `unknown_tool`, `bad_arguments`, or what the tool raised.
        """
        if self._tool_manager.get_tool(name) is None:
            raise ToolError(Refusal(CommonCategory.UNKNOWN_TOOL).public_text())
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError:
            raise  # its text is the SDK's fixed one; ToolBoundary keeps tools from reaching it
        except ToolError as exc:
            if exc.__cause__ is not None and not isinstance(exc.__cause__, ToolError):
                raise ToolError(Refusal(CommonCategory.BAD_ARGUMENTS).public_text()) from None
            raise
