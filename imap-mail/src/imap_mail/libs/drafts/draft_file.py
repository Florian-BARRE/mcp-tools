# ====== Code Summary ======
# DraftFile: one file read for a draft, checked (type, content), with the name the recipient sees
# and, for an inline image, the name its HTML body uses.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field

# ====== Local Project Imports ======
from .file_kind import FileKind


@dataclass(frozen=True)
class DraftFile:
    """One file of a draft.

    Attributes:
        path (str): The path as the client gave it ("outbox/..." or "drop/...").
        filename (str): The name shown to the recipient (the file's own name).
        kind (FileKind): Its checked type.
        data (bytes): Its content.
        cid (str | None): The name its HTML body uses (`cid:<cid>`), for an inline image.
    """

    path: str
    filename: str
    kind: FileKind
    data: bytes = field(repr=False)
    cid: str | None = None

    def describe(self) -> dict[str, object]:
        """The tool's view: everything but the content."""
        return {
            "path": self.path,
            "filename": self.filename,
            "content_type": self.kind.mime,
            "size": len(self.data),
            "cid": self.cid,
        }
