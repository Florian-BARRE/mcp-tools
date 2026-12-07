# ====== Code Summary ======
# TnefUnpacker: opens an Outlook winmail.dat (TNEF) and returns the files it carries. A file that
# cannot be read as TNEF yields nothing, and the caller keeps it as it is: a broken winmail.dat is
# never fatal. tnefparse logs values read from the file (checksums, version bytes, property data)
# and may warn: its logger is disabled and its warnings ignored, so only this unit's own line
# (the error's type) is ever logged about a winmail.dat.

# ====== Standard Library Imports ======
from __future__ import annotations

import logging
import mimetypes
import warnings
from dataclasses import dataclass, field
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from tnefparse import TNEF

# ====== Constants ======
TNEF_TYPES: Final[frozenset[str]] = frozenset({"application/ms-tnef", "application/vnd.ms-tnef"})
TNEF_NAME: Final[str] = "winmail.dat"
DEFAULT_TYPE: Final[str] = "application/octet-stream"
_PARSER_LOGGER: Final[str] = "tnefparse"


@dataclass(frozen=True)
class TnefFile:
    """One file found in a winmail.dat.

    Attributes:
        filename (str): Its name (untrusted), "attachment" when it has none.
        content_type (str): Its MIME type, guessed from its name.
        payload (bytes): Its content.
    """

    filename: str
    content_type: str
    payload: bytes = field(repr=False)


class TnefUnpacker(LoggerClass):
    """Unpack Outlook winmail.dat files."""

    def __init__(self) -> None:
        LoggerClass.__init__(self)
        # The parser's records carry values from the file: none of them may reach a log.
        parser_logger = logging.getLogger(_PARSER_LOGGER)
        parser_logger.disabled = True
        parser_logger.propagate = False

    @staticmethod
    def is_tnef(content_type: str, filename: str) -> bool:
        """Whether a part is a winmail.dat, by its type or its name."""
        return content_type in TNEF_TYPES or filename.lower() == TNEF_NAME

    def unpack(self, payload: bytes) -> list[TnefFile]:
        """The files of a winmail.dat; empty when it holds none or cannot be read.

        Args:
            payload (bytes): The winmail.dat's content.

        Returns:
            list[TnefFile]: Its files, in order.
        """
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                attachments = TNEF(payload).attachments
        except Exception as err:  # noqa: BLE001 - tnefparse raises many types; the file is kept raw
            self.logger.warning(
                f"winmail.dat not readable, kept as is (error={type(err).__name__})"
            )
            return []
        files: list[TnefFile] = []
        for attachment in attachments:
            if not attachment.data:
                continue
            raw_name = attachment.long_filename() or attachment.name or ""
            name = (
                raw_name.decode(errors="replace") if isinstance(raw_name, bytes) else str(raw_name)
            )
            name = name.strip("\x00").strip() or "attachment"
            content_type = mimetypes.guess_type(name)[0] or DEFAULT_TYPE
            files.append(TnefFile(name, content_type, bytes(attachment.data)))
        return files
