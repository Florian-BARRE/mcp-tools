# ====== Code Summary ======
# FakeFetch: renders the FETCH answers of FakeImapServer for one message, as a server does for
# the items the session asks: UID, FLAGS, RFC822.SIZE, BODY.PEEK[] and
# BODY.PEEK[HEADER.FIELDS (...)], each with an optional partial range `<0.N>` that cuts what is
# sent. Test code only.

# ====== Standard Library Imports ======
from __future__ import annotations

import re

_SECTION = re.compile(rb"BODY(?:\.PEEK)?\[([^\]]*)\](?:<0\.(\d+)>)?", re.IGNORECASE)
_FIELDS = re.compile(rb"HEADER\.FIELDS \(([^)]*)\)", re.IGNORECASE)


class FakeFetch:
    """The FETCH answer of one message."""

    @staticmethod
    def _header_fields(raw: bytes, names: set[bytes]) -> bytes:
        """The header lines (with their folded continuations) whose name is asked."""
        header = raw.split(b"\r\n\r\n", 1)[0]
        kept, keep = [], False
        for line in header.split(b"\r\n"):
            if line[:1] in (b" ", b"\t"):
                if keep:
                    kept.append(line)
                continue
            keep = line.split(b":", 1)[0].strip().upper() in names
            if keep:
                kept.append(line)
        return b"\r\n".join(kept) + b"\r\n\r\n"

    @classmethod
    def render(
        cls, number: int, uid: int, raw: bytes, flags: set[str], items: bytes
    ) -> tuple[bytes, int]:
        """`* <number> FETCH (...)` for the asked items, and the bytes of content it carries."""
        upper = items.upper()
        parts = [b"UID %d" % uid]
        if b"FLAGS" in upper:
            parts.append(b"FLAGS (" + " ".join(sorted(flags)).encode() + b")")
        if b"RFC822.SIZE" in upper:
            parts.append(b"RFC822.SIZE %d" % len(raw))
        literal = b""
        if section := _SECTION.search(items):
            spec, partial = section.group(1), section.group(2)
            if fields := _FIELDS.search(spec):
                data = cls._header_fields(raw, set(fields.group(1).upper().split()))
            else:
                data = raw
            if partial is not None:
                data = data[: int(partial)]
            name = b"BODY[" + spec + b"]" + (b"<0>" if partial is not None else b"")
            literal = data
            parts.append(name + b" {%d}\r\n" % len(data) + data)
        return b"* %d FETCH (" % number + b" ".join(parts) + b")\r\n", len(literal)
