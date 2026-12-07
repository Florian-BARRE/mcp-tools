# ====== Code Summary ======
# UvicornRunner: serves an ASGI app with uvicorn until the process is stopped (the one blocking call
# of `serve`, kept apart so the command line can be tested without a server).

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
import uvicorn


class UvicornRunner:
    """Serve an app over HTTP."""

    def run(self, app: Any, host: str, port: int) -> None:
        """Serve `app` on `host:port` until stopped (SIGTERM from systemd or Docker).

        Args:
            app (Any): The ASGI app.
            host (str): The address to listen on.
            port (int): The port to listen on.
        """
        # log_config=None: uvicorn's loggers keep no handler of their own and reach ThirdPartyLogs
        # (installed by LogSetup), which drops their values; no access log (paths, addresses).
        uvicorn.run(app, host=host, port=port, log_level="info", access_log=False, log_config=None)
