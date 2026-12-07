# ====== Code Summary ======
# SaveStatus and SavedFile: what one download did (written now, or the same file already there)
# and how the tool reports it: the task's local file and the Dropbox file it came from.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# ====== Third-Party Library Imports ======
from mcp_server_base import WrittenFile

# ====== Local Project Imports ======
from ..public_models import Entry


class SaveStatus(str, Enum):
    """What a download did."""

    SAVED = "saved"
    ALREADY_SAVED = "already_saved"


@dataclass(frozen=True)
class SavedFile:
    """The outcome of one download.

    Attributes:
        status (SaveStatus): Written now, or already there with the same content.
        local (WrittenFile): The file in the task's drop folder.
        source (Entry): The Dropbox file.
    """

    status: SaveStatus
    local: WrittenFile
    source: Entry

    def describe(self) -> dict[str, object]:
        """The outcome as the tool returns it."""
        return {
            "status": self.status.value,
            **self.local.describe(),
            "dropbox": self.source.describe(),
        }
