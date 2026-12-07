# ====== Code Summary ======
# LogCapture: collects every log line written while it is active, so a test can assert that nothing
# sensitive (a secret, a path, a remote text) reached the log.

# ====== Standard Library Imports ======
from __future__ import annotations

from types import TracebackType

# ====== Third-Party Library Imports ======
import loggerplusplus


class LogCapture:
    """A temporary log sink; use it as a context manager."""

    lines: list[str]
    _sink_id: int | None

    def __init__(self) -> None:
        self.lines = []
        self._sink_id = None

    @property
    def text(self) -> str:
        """Every captured line, joined."""
        return "".join(self.lines)

    def __enter__(self) -> LogCapture:
        self._sink_id = loggerplusplus.add(self.lines.append, level="DEBUG", format="{message}")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._sink_id is not None:
            loggerplusplus.remove(self._sink_id)
