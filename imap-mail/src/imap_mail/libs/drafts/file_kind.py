# ====== Code Summary ======
# FileKind: the closed set of file types a draft may carry, each with its MIME type, the first
# bytes its content must start with (or clean UTF-8 text), and whether it may be shown inline;
# FileKind.from_name picks one by the file's extension.

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum
from pathlib import PurePosixPath
from typing import Final

# ====== Constants ======
_ZIP: Final[tuple[bytes, ...]] = (b"PK\x03\x04",)
_OLE: Final[tuple[bytes, ...]] = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
_OOXML: Final[str] = "application/vnd.openxmlformats-officedocument"
_ODF: Final[str] = "application/vnd.oasis.opendocument"


class FileKind(Enum):
    """A file type a draft may carry. An empty `magic` means a text file (no NUL, valid UTF-8)."""

    PNG = ("image/png", (b"\x89PNG\r\n\x1a\n",), True, ("png",))
    JPEG = ("image/jpeg", (b"\xff\xd8\xff",), True, ("jpg", "jpeg"))
    GIF = ("image/gif", (b"GIF87a", b"GIF89a"), True, ("gif",))
    WEBP = ("image/webp", (b"RIFF",), True, ("webp",))
    PDF = ("application/pdf", (b"%PDF-",), False, ("pdf",))
    DOCX = (f"{_OOXML}.wordprocessingml.document", _ZIP, False, ("docx",))
    XLSX = (f"{_OOXML}.spreadsheetml.sheet", _ZIP, False, ("xlsx",))
    PPTX = (f"{_OOXML}.presentationml.presentation", _ZIP, False, ("pptx",))
    ODT = (f"{_ODF}.text", _ZIP, False, ("odt",))
    ODS = (f"{_ODF}.spreadsheet", _ZIP, False, ("ods",))
    ODP = (f"{_ODF}.presentation", _ZIP, False, ("odp",))
    ZIP = ("application/zip", _ZIP, False, ("zip",))
    DOC = ("application/msword", _OLE, False, ("doc",))
    XLS = ("application/vnd.ms-excel", _OLE, False, ("xls",))
    PPT = ("application/vnd.ms-powerpoint", _OLE, False, ("ppt",))
    TXT = ("text/plain", (), False, ("txt",))
    CSV = ("text/csv", (), False, ("csv",))
    MD = ("text/markdown", (), False, ("md",))
    ICS = ("text/calendar", (), False, ("ics",))

    def __init__(
        self, mime: str, magic: tuple[bytes, ...], inline_ok: bool, extensions: tuple[str, ...]
    ) -> None:
        self.mime = mime
        self.magic = magic
        self.inline_ok = inline_ok
        self.extensions = extensions

    @property
    def maintype(self) -> str:
        """The part before the slash, e.g. "image"."""
        return self.mime.split("/", 1)[0]

    @property
    def subtype(self) -> str:
        """The part after the slash, e.g. "png"."""
        return self.mime.split("/", 1)[1]

    @classmethod
    def from_name(cls, name: str) -> FileKind | None:
        """The kind of a file name, by its extension (case ignored); None when not allowed."""
        extension = PurePosixPath(name).suffix.lower().lstrip(".")
        return next((kind for kind in cls if extension in kind.extensions), None)

    def matches(self, data: bytes) -> bool:
        """True when the content looks like this kind (magic prefix, or clean UTF-8 text)."""
        if not self.magic:
            if b"\x00" in data:
                return False
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                return False
            return True
        if self is FileKind.WEBP:
            return data.startswith(b"RIFF") and data[8:12] == b"WEBP"
        return data.startswith(self.magic)
