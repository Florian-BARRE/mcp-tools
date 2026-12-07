# ====== Code Summary ======
# FakeRunner: stands for uvicorn in the command line's `serve`, recording the app it would serve
# instead of blocking on a port.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from mcp_server_base import UvicornRunner


class FakeRunner(UvicornRunner):
    """Record what `serve` would run.

    Attributes:
        served (list[tuple[str, int]]): The host and port of each app served.
    """

    def __init__(self) -> None:
        self.served: list[tuple[str, int]] = []

    def run(self, app: Any, host: str, port: int) -> None:
        """Record instead of serving."""
        self.served.append((host, port))
