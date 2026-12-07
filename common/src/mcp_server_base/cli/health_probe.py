# ====== Code Summary ======
# HealthProbe: asks a running server its liveness (`GET /api/health` on the loopback), for the
# Docker HEALTHCHECK and for an operator; bounded by a short timeout.

# ====== Standard Library Imports ======
from __future__ import annotations

import urllib.error
import urllib.request
from typing import Final

# ====== Internal Project Imports ======
from ..http_app import HEALTH_PATH

# ====== Constants ======
TIMEOUT_SECONDS: Final[float] = 3.0
_ANY_ADDRESS: Final[frozenset[str]] = frozenset({"0.0.0.0", "::", ""})


class HealthProbe:
    """Probe a server listening on this machine."""

    def alive(self, host: str, port: int) -> bool:
        """Whether the server on `host:port` answers its liveness probe with 200.

        Args:
            host (str): The address it listens on (any-address means the loopback).
            port (int): Its port.

        Returns:
            bool: True when the probe answered 200 in time.
        """
        target = "127.0.0.1" if host in _ANY_ADDRESS else host
        if ":" in target and not target.startswith("["):
            target = f"[{target}]"  # an IPv6 address in a URL
        url = f"http://{target}:{port}{HEALTH_PATH}"
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
                return response.status == 200
        except urllib.error.URLError, OSError, ValueError:
            return False
