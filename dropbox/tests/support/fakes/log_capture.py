# ====== Code Summary ======
# LogCapture: collects every loggerplusplus line written while a block runs, so a test can prove
# that no remote text, path or secret reached the log.

# ====== Standard Library Imports ======
from __future__ import annotations

from types import TracebackType

# ====== Third-Party Library Imports ======
import loggerplusplus


class LogCapture:
    """Capture log lines inside a `with` block.

    Attributes:
        lines (list[str]): The lines written.
    """

    def __init__(self) -> None:
        self.lines: list[str] = []
        self._sink: int | None = None

    def __enter__(self) -> LogCapture:
        self._sink = loggerplusplus.add(
            lambda message: self.lines.append(str(message)), level="DEBUG"
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._sink is not None:
            loggerplusplus.remove(self._sink)

    def contains(self, text: str) -> bool:
        """Whether any captured line contains `text`."""
        return any(text in line for line in self.lines)
