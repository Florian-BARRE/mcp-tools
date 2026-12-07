# ====== Code Summary ======
# FakeAccount: the small Dropbox account every fake answers from (folders, files and their
# content), with the wire metadata Dropbox would send for each entry and the SDK object it decodes
# to. A test may add entries to its own instance.

# ====== Standard Library Imports ======
from __future__ import annotations

import hashlib
from typing import Any, Final

# ====== Third-Party Library Imports ======
from dropbox import files, stone_serializers
from dropbox_server.libs.content_hash import ContentHasher

# ====== Constants ======
MODIFIED: Final[str] = "2026-11-20T10:00:00Z"
FOLDERS: Final[tuple[str, ...]] = ("/Clients", "/Clients/ACME", "/Private")
FILES: Final[dict[str, bytes]] = {
    "/Clients/ACME/quote.pdf": b"%PDF quote ACME",
    "/Clients/ACME/notes.txt": b"hello from the fake Dropbox\n",
    "/Private/photo.jpg": b"\xff\xd8photo",
}


class FakeAccount:
    """A fixed account, copied per instance.

    Attributes:
        folders (list[str]): Folder paths as displayed.
        files (dict[str, bytes]): File paths as displayed, and their content.
    """

    def __init__(self) -> None:
        self.folders: list[str] = list(FOLDERS)
        self.files: dict[str, bytes] = dict(FILES)

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _id(path: str) -> str:
        return "id:" + hashlib.sha256(path.encode()).hexdigest()[:12]

    # =======================
    #   Public Methods
    # =======================
    @staticmethod
    def file_wire(path: str, content: bytes) -> dict[str, Any]:
        """The wire metadata of a file at `path` holding `content`."""
        return {
            ".tag": "file",
            "name": path.rsplit("/", 1)[-1],
            "id": FakeAccount._id(path),
            "rev": hashlib.sha256(path.encode() + content).hexdigest()[:16],
            "client_modified": MODIFIED,
            "server_modified": MODIFIED,
            "size": len(content),
            "path_lower": path.lower(),
            "path_display": path,
            "content_hash": ContentHasher.of_bytes(content),
        }

    @staticmethod
    def decode(wire: dict[str, Any]) -> Any:
        """The SDK object of wire metadata."""
        return stone_serializers.json_compat_obj_decode(files.Metadata_validator, wire)

    def paths(self) -> list[str]:
        """Every entry, folders first."""
        return [*self.folders, *self.files]

    def wire(self, path: str) -> dict[str, Any] | None:
        """The wire metadata of the entry at `path` (any case); None when absent."""
        for known, content in self.files.items():
            if known.lower() == path.lower():
                return self.file_wire(known, content)
        for known in self.folders:
            if known.lower() == path.lower():
                return {
                    ".tag": "folder",
                    "name": known.rsplit("/", 1)[-1],
                    "id": self._id(known),
                    "path_lower": known.lower(),
                    "path_display": known,
                }
        return None

    def children(self, folder_lower: str) -> list[dict[str, Any]]:
        """The wire metadata of the direct children of a canonical folder."""
        return [
            found
            for path in self.paths()
            if path.rsplit("/", 1)[0].lower() == folder_lower and (found := self.wire(path))
        ]

    def search(self, query: str, scope_lower: str, limit: int) -> list[dict[str, Any]]:
        """Entries whose path contains `query` (any case) under `scope_lower`, at most `limit`."""
        return [
            found
            for path in self.paths()
            if query.lower() in path.lower()
            and path.lower().startswith(scope_lower)
            and (found := self.wire(path))
        ][:limit]

    def by_revision(self, asked: str) -> tuple[dict[str, Any], bytes] | None:
        """The file whose revision is `asked` (`rev:<rev>`) and its content."""
        for path, content in self.files.items():
            wire = self.file_wire(path, content)
            if asked == f"rev:{wire['rev']}":
                return wire, content
        return None
