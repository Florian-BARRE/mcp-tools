# ====== Code Summary ======
# SavedFile: the outcome of saving one attachment into a task's drop folder, as the tool reports
# it; a file saved after a partial duplicate search says so (`dedup: partial`).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# ====== Local Project Imports ======
from ..drafts import DROP_PREFIX
from .attachment_part import AttachmentPart
from .save_status import SaveStatus


@dataclass(frozen=True)
class SavedFile:
    """The outcome of saving one attachment.

    Attributes:
        part (AttachmentPart): The attachment.
        sha256 (str): The hex digest of its content.
        status (SaveStatus): What the saver did.
        local_path (Path | None): The file on disk, None when it was not written (too large).
        relative_path (str | None): Its path under the task's drop folder, None when not written.
        dedup_complete (bool): False when the file was saved although the bounded duplicate search
            could not read every candidate in the message folder.
    """

    part: AttachmentPart
    sha256: str
    status: SaveStatus
    local_path: Path | None = None
    relative_path: str | None = None
    dedup_complete: bool = True

    def describe(self) -> dict[str, object]:
        """The tool's view of the outcome (never the content)."""
        return {
            **self.part.describe(),
            "sha256": self.sha256,
            "status": self.status.value,
            "local_path": str(self.local_path) if self.local_path else None,
            "relative_path": self.relative_path,
            "draft_path": f"{DROP_PREFIX}{self.relative_path}" if self.relative_path else None,
            "dedup": "complete" if self.dedup_complete else "partial",
        }
