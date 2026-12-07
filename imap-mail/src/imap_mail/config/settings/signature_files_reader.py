# ====== Code Summary ======
# SignatureFiles: the files of a mailbox's signature folder as read at startup (signature.html,
# signature.txt when there is one, every other regular file as an image candidate);
# SignatureFilesReader reads them from IMAP_MAIL_SIGNATURE_DIR, bounded (count, sizes), links
# never followed, and reports a problem by variable name and fixed reason, never a content or a
# path. Their meaning is checked by the libs (SignatureBuilder).

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

# ====== Constants ======
SIGNATURE_DIR_NAME: Final[str] = "IMAP_MAIL_SIGNATURE_DIR"
HTML_NAME: Final[str] = "signature.html"
TEXT_NAME: Final[str] = "signature.txt"
MAX_ENTRIES: Final[int] = 20
MAX_FILE_BYTES: Final[int] = 256 * 1024


@dataclass(frozen=True)
class SignatureFiles:
    """The files of a signature folder.

    Attributes:
        html (str): signature.html.
        text (str | None): signature.txt, when present.
        images (tuple[tuple[str, bytes], ...]): Every other file: (name, content).
    """

    html: str
    text: str | None
    images: tuple[tuple[str, bytes], ...] = field(default=(), repr=False)


class _RefusedError(Exception):
    """A fixed reason the folder is refused."""


class SignatureFilesReader:
    """Read the signature folder named by the settings.

    Args:
        raw (Mapping[str, str]): The raw settings.
    """

    _raw: Mapping[str, str]
    _problems: list[str]

    def __init__(self, raw: Mapping[str, str]) -> None:
        self._raw = raw
        self._problems = []

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _read(directory: int, name: str) -> bytes:
        """One regular file of the folder, opened without following a link, bounded."""
        try:
            handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        except OSError:
            raise _RefusedError("holds a file that cannot be read (or a link)") from None
        try:
            if not stat.S_ISREG(os.fstat(handle).st_mode):
                raise _RefusedError("holds something that is not a regular file")
            data = os.read(handle, MAX_FILE_BYTES + 1)
        finally:
            os.close(handle)
        if len(data) > MAX_FILE_BYTES:
            raise _RefusedError("holds a file over 256 KB")
        return data

    @staticmethod
    def _text(data: bytes) -> str:
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            raise _RefusedError("holds a signature file that is not UTF-8") from None

    def _files(self, path: str) -> SignatureFiles:
        try:
            directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError:
            raise _RefusedError("is not a readable folder") from None
        try:
            names = sorted(name for name in os.listdir(directory) if not name.startswith("."))
            if len(names) > MAX_ENTRIES:
                raise _RefusedError(f"holds more than {MAX_ENTRIES} files")
            if HTML_NAME not in names:
                raise _RefusedError(f"has no {HTML_NAME}")
            files = {name: self._read(directory, name) for name in names}
        finally:
            os.close(directory)
        text = files.pop(TEXT_NAME, None)
        return SignatureFiles(
            html=self._text(files.pop(HTML_NAME)),
            text=self._text(text) if text is not None else None,
            images=tuple(files.items()),
        )

    # =======================
    #   Public Methods
    # =======================
    @property
    def problems(self) -> list[str]:
        """The problems found."""
        return list(self._problems)

    def read(self) -> SignatureFiles | None:
        """The signature's files, or None when no folder is set (or it is refused)."""
        value = self._raw.get(SIGNATURE_DIR_NAME)
        path = value.strip() if isinstance(value, str) else ""
        if not path:
            return None
        try:
            return self._files(path)
        except _RefusedError as refused:
            self._problems.append(f"{SIGNATURE_DIR_NAME} {refused}")
            return None
