# ====== Code Summary ======
# FileNamer: turns names chosen by senders (anything: slashes, control characters, 300
# characters, a leading dot, no extension, CJK or emoji) into safe file and folder names, and
# lists the free names to try when one is taken ("name (2).ext", "name (3).ext"...). Every name is
# bounded in characters and in UTF-8 bytes (a file system allows 255 bytes per component), cut on
# a character boundary, the extension kept and room left for the collision suffix.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from datetime import datetime
from typing import Final

# ====== Constants ======
# Characters no file name may hold on Linux, Windows or in Nextcloud.
_FORBIDDEN: Final[re.Pattern[str]] = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]')
_SPACES: Final[re.Pattern[str]] = re.compile(r"\s+")
MAX_NAME_CHARS: Final[int] = 150
MAX_SUBJECT_CHARS: Final[int] = 80
MAX_EXTENSION_CHARS: Final[int] = 10
# The file system's limit of one path component, in bytes.
MAX_COMPONENT_BYTES: Final[int] = 255
# A file name leaves 15 bytes for " (NN)" collision suffixes.
MAX_NAME_BYTES: Final[int] = 240
# The subject's share of a folder name (date, separators and uid take at most 29 bytes more).
MAX_SUBJECT_BYTES: Final[int] = 160


class FileNamer:
    """Safe names for a task's drop folder.

    Examples:
        >>> FileNamer().file_name("../../etc/passwd")
        '_.._etc_passwd'
        >>> FileNamer().message_folder(datetime(2026, 11, 20), "Re: CR copil", "2819")
        '2026-11-20 - Re_ CR copil - uid2819'
    """

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _clean(raw: str) -> str:
        """NFC-normalized, forbidden characters as "_", spaces collapsed, ends trimmed."""
        text = unicodedata.normalize("NFC", raw)
        text = _FORBIDDEN.sub("_", text)
        return _SPACES.sub(" ", text).strip(" .")

    @staticmethod
    def _cut(text: str, max_chars: int, max_bytes: int) -> str:
        """At most `max_chars` characters and `max_bytes` UTF-8 bytes, cut between characters."""
        text = text[:max_chars]
        data = text.encode("utf-8")
        if len(data) <= max_bytes:
            return text
        return data[:max_bytes].decode("utf-8", errors="ignore")

    def _fit(self, stem: str, suffix: str, ext: str, max_chars: int, max_bytes: int) -> str:
        """ "<stem><suffix>.<ext>" within both limits: only the stem is shortened."""
        tail = f"{suffix}.{ext}" if ext else suffix
        room_chars = max_chars - len(tail)
        room_bytes = max_bytes - len(tail.encode("utf-8"))
        cut = self._cut(stem, room_chars, room_bytes).rstrip(" .") or "attachment"
        return f"{cut}{tail}"

    @staticmethod
    def _split(name: str) -> tuple[str, str]:
        """The stem and the extension (without its dot; '' when there is none)."""
        stem, dot, ext = name.rpartition(".")
        if not dot or not stem or len(ext) > MAX_EXTENSION_CHARS:
            return name, ""
        return stem, ext

    # =======================
    #   Public Methods
    # =======================
    def file_name(self, raw: str) -> str:
        """A safe file name: extension kept, no leading dot, at most MAX_NAME_CHARS characters
        and MAX_NAME_BYTES bytes."""
        name = self._clean(raw).lstrip(".").strip() or "attachment"
        if len(name) <= MAX_NAME_CHARS and len(name.encode("utf-8")) <= MAX_NAME_BYTES:
            return name
        stem, ext = self._split(name)
        return self._fit(stem, "", ext, MAX_NAME_CHARS, MAX_NAME_BYTES)

    def message_folder(self, date: datetime | None, subject: str | None, uid: str) -> str:
        """The folder of one message's attachments: "<date> - <subject> - uid<uid>"."""
        day = date.strftime("%Y-%m-%d") if date else "sans-date"
        cleaned = self._clean(subject or "")
        title = (
            self._cut(cleaned, MAX_SUBJECT_CHARS, MAX_SUBJECT_BYTES).rstrip(" .") or "sans objet"
        )
        return f"{day} - {title} - uid{uid}"

    def candidates(self, name: str, count: int) -> Iterator[str]:
        """`name`, then "stem (2).ext", "stem (3).ext"...: `count` names in all, each at most
        MAX_COMPONENT_BYTES bytes (the stem gives way to the suffix, never the extension)."""
        yield name
        stem, ext = self._split(name)
        for n in range(2, count + 1):
            yield self._fit(stem, f" ({n})", ext, MAX_COMPONENT_BYTES, MAX_COMPONENT_BYTES)
