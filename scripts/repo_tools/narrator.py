# ====== Code Summary ======
# Narrator: the log of the repository scripts, on stderr, with the START / END narration and a run
# id. The scripts stay standard-library only, so they run before any project is synced;
# loggerplusplus is the servers' logger, not theirs.

# ====== Standard Library Imports ======
from __future__ import annotations

import secrets
import sys
from typing import TextIO


class Narrator:
    """Write one script's log lines.

    Args:
        identifier (str): The script's name, at the start of every line.
        stream (TextIO | None): Where to write (stderr when None).
    """

    run_id: str
    _identifier: str
    _stream: TextIO

    def __init__(self, identifier: str, stream: TextIO | None = None) -> None:
        self.run_id = secrets.token_hex(4)
        self._identifier = identifier
        self._stream = stream or sys.stderr

    def _write(self, level: str, message: str) -> None:
        self._stream.write(f"{level:<7} {self._identifier}: {message}\n")
        self._stream.flush()

    def info(self, message: str) -> None:
        """Write a step."""
        self._write("INFO", message)

    def error(self, message: str) -> None:
        """Write a failure and its cause."""
        self._write("ERROR", message)
