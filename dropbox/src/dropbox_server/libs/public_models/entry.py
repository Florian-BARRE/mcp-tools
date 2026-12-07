# ====== Code Summary ======
# Entry: one Dropbox file or folder as the tools describe it, built from the SDK's metadata. Only
# the fields a client needs: kind, name, path, id, and for a file its revision, size, last change
# and Dropbox content hash. Anything the server cannot use (a deleted entry, no canonical path, an
# unknown kind) gives no entry at all.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# ====== Third-Party Library Imports ======
from dropbox import files

# ====== Local Project Imports ======
from .entry_kind import EntryKind


@dataclass(frozen=True)
class Entry:
    """One Dropbox file or folder.

    Attributes:
        kind (EntryKind): File or folder.
        name (str): Its name.
        path (str): Its full path as Dropbox displays it (shown, never used for a decision).
        path_lower (str): Dropbox's canonical path (what the folder guard decides on).
        id (str): Dropbox's stable id.
        rev (str | None): The file's revision (files only): a download asks exactly this one.
        size (int | None): Bytes (files only).
        modified (str | None): Last change on Dropbox, ISO 8601 (files only).
        content_hash (str | None): Dropbox's content hash (files only).
    """

    kind: EntryKind
    name: str
    path: str
    path_lower: str
    id: str
    rev: str | None = None
    size: int | None = None
    modified: str | None = None
    content_hash: str | None = None

    # =======================
    #   Public Methods
    # =======================
    @classmethod
    def from_metadata(cls, metadata: Any) -> Entry | None:
        """The entry of an SDK metadata object.

        Args:
            metadata (Any): A `files.FileMetadata` or `files.FolderMetadata` (anything else: None).

        Returns:
            Entry | None: The entry; None for a deleted entry, an unknown kind or no path.
        """
        if not isinstance(getattr(metadata, "path_lower", None), str) or not getattr(
            metadata, "path_display", None
        ):
            return None
        if isinstance(metadata, files.FileMetadata):
            return cls(
                kind=EntryKind.FILE,
                name=metadata.name,
                path=metadata.path_display,
                path_lower=metadata.path_lower,
                id=metadata.id,
                rev=metadata.rev,
                size=metadata.size,
                modified=metadata.server_modified.isoformat() if metadata.server_modified else None,
                content_hash=metadata.content_hash,
            )
        if isinstance(metadata, files.FolderMetadata):
            return cls(
                kind=EntryKind.FOLDER,
                name=metadata.name,
                path=metadata.path_display,
                path_lower=metadata.path_lower,
                id=metadata.id,
            )
        return None

    def describe(self) -> dict[str, object]:
        """The entry as a tool returns it (a folder without the file-only fields)."""
        described: dict[str, object] = {
            "kind": self.kind.value,
            "name": self.name,
            "path": self.path,
            "id": self.id,
        }
        if self.kind is EntryKind.FILE:
            described.update(
                rev=self.rev, size=self.size, modified=self.modified, content_hash=self.content_hash
            )
        return described
