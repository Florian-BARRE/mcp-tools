# ====== Code Summary ======
# EchoTools: a tool set for the HTTP tests: `echo` answers its text, `refuse` raises a Refusal and
# `explode` an unexpected error carrying a sensitive text.

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp_server_base import CommonCategory, Refusal, ToolBoundary, ToolSet

SENSITIVE = "sk-live-secret at /srv/private/file"


class EchoTools(ToolSet):
    """Three tools that answer, refuse or fail."""

    def echo(self, text: str) -> dict:
        """Answer `text`."""
        return {"text": text}

    def refuse(self, task: str) -> dict:
        """Always refuse."""
        raise Refusal(CommonCategory.BAD_TASK)

    def explode(self) -> dict:
        """Always fail unexpectedly."""
        raise RuntimeError(SENSITIVE)

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        for fn in (self.echo, self.refuse, self.explode):
            mcp.tool(name=fn.__name__, description=fn.__doc__)(boundary.wrap(fn))
