# ====== Code Summary ======
# HttpAppBuilder: assembles the ASGI app of a server, outermost first: the liveness probe (no key),
# the host check (HostGuard: allowed Host, no Origin), the bearer-key gate, the error-body guard
# (fixed JSON-RPC errors), then the MCP streamable-HTTP endpoint (`/mcp`, stateless, JSON answers)
# with the server's tools. The SDK's own host check is off: it logs the refused values, HostGuard
# makes the same check without them.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from mcp.server.transport_security import TransportSecuritySettings

# ====== Internal Project Imports ======
from ..refusal import ToolBoundary
from ..settings import ServerSettings

# ====== Local Project Imports ======
from .bearer_auth import BearerAuth
from .error_body_guard import ErrorBodyGuard
from .guarded_mcp_server import GuardedMCPServer
from .health_endpoint import HealthEndpoint
from .host_guard import HostGuard
from .tool_set import ToolSet


class HttpAppBuilder:
    """Build the ASGI app of one server.

    Args:
        name (str): The server's name (shown to MCP clients and by the probe).
        version (str): The server's version.
    """

    _name: str
    _version: str

    def __init__(self, name: str, version: str) -> None:
        self._name = name
        self._version = version

    # =======================
    #   Public Methods
    # =======================
    def build(self, settings: ServerSettings, tool_sets: list[ToolSet]) -> Any:
        """Return the app to serve.

        Args:
            settings (ServerSettings): The checked HTTP settings (keys, allowed hosts).
            tool_sets (list[ToolSet]): The tools to expose.

        Returns:
            Any: The ASGI application (a Starlette app wrapped by the gate and the probe).
        """
        mcp = GuardedMCPServer(self._name, version=self._version)
        boundary = ToolBoundary()
        for tool_set in tool_sets:
            tool_set.register(mcp, boundary)
        inner = mcp.streamable_http_app(
            json_response=True,
            stateless_http=True,
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        )
        gated = BearerAuth(ErrorBodyGuard(inner), settings.mcp_keys)
        return HealthEndpoint(HostGuard(gated, settings.allowed_hosts), self._name, self._version)
