# ====== Code Summary ======
# ThirdPartyLogs: the standard-library logging handler of a server process. The libraries (mcp,
# uvicorn, starlette) put request values into their log text (a refused Host, a parse error that
# quotes the body, a traceback with arguments), so a record keeps only its static template: the
# message format when it has arguments (the arguments are dropped), a fixed text otherwise, and the
# exception's type without its text or traceback. Records then go to the loggerplusplus sinks.

# ====== Standard Library Imports ======
from __future__ import annotations

import logging
from typing import Final

# ====== Third-Party Library Imports ======
import loggerplusplus

# ====== Constants ======
WITHHELD: Final[str] = "detail withheld"


class ThirdPartyLogs(logging.Handler):
    """Forward standard-library records, reduced to their static part, to loggerplusplus."""

    @staticmethod
    def reduce(record: logging.LogRecord) -> str:
        """The text kept of `record`: its template (when it has arguments) and its error type."""
        text = record.msg if isinstance(record.msg, str) and record.args else WITHHELD
        if record.exc_info and record.exc_info[0] is not None:
            text = f"{text} ({record.exc_info[0].__name__})"
        return text

    def emit(self, record: logging.LogRecord) -> None:
        """Send the reduced record at its level, labeled with its logger's name."""
        try:
            level: str | int = loggerplusplus.logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        loggerplusplus.logger.bind(identifier=record.name).log(level, self.reduce(record))

    @classmethod
    def install(cls, level: str) -> None:
        """Make this the only handler of the root logger, at `level`."""
        logging.basicConfig(handlers=[cls()], level=level, force=True)
