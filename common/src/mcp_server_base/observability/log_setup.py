# ====== Code Summary ======
# LogSetup: configures the loggerplusplus sinks once, for the entry point only: one sink on stderr
# (the journal under systemd, `docker logs` in a container), at the chosen level, and the
# standard-library logging of the libraries routed into it through ThirdPartyLogs (redacted).

# ====== Standard Library Imports ======
from __future__ import annotations

import sys
from typing import Final

# ====== Third-Party Library Imports ======
import loggerplusplus

# ====== Local Project Imports ======
from .third_party_logs import ThirdPartyLogs

# ====== Constants ======
DEFAULT_LEVEL: Final[str] = "INFO"


class LogSetup:
    """The log sinks of a server process.

    Args:
        level (str): The lowest level written (DEBUG, INFO, WARNING, ERROR).
    """

    _level: str

    def __init__(self, level: str = DEFAULT_LEVEL) -> None:
        self._level = level

    def install(self) -> None:
        """Replace every sink by one stderr sink at the chosen level; route the libraries' logs."""
        loggerplusplus.remove()
        loggerplusplus.add(sys.stderr, level=self._level)
        ThirdPartyLogs.install(self._level)
