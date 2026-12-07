# ====== Code Summary ======
# RawSettings: builds a complete, valid raw environment of dropbox on a test's temporary
# folder (the drop root made, the purge marker written), with fake credentials, to change one
# variable at a time.

# ====== Standard Library Imports ======
from __future__ import annotations

from pathlib import Path

# ====== Third-Party Library Imports ======
from mcp_server_base import MARKER_NAME

KEY = "dropbox-test-key-0123"
APP_SECRET = "fake-app-secret-456"
REFRESH_TOKEN = "fake-refresh-token-789"


class RawSettings:
    """A valid raw environment under `base`.

    Args:
        base (Path): A temporary folder.
    """

    def __init__(self, base: Path) -> None:
        self.drop_root = base / "drop"
        self.drop_root.mkdir(parents=True, exist_ok=True)
        (self.drop_root / MARKER_NAME).write_text("", encoding="utf-8")

    def build(self, **overrides: str) -> dict[str, str]:
        """The raw settings, with `overrides` (variable suffix → value, '' to unset)."""
        raw = {
            "PORT": "8100",
            "MCP_TOKEN": KEY,
            "DROP_ROOT": str(self.drop_root),
            "MAX_FILE_MB": "1",
            "APP_KEY": "fake-app-key",
            "APP_SECRET": APP_SECRET,
            "REFRESH_TOKEN": REFRESH_TOKEN,
            "ALLOWED_ROOTS": "/Clients",
        }
        raw.update(overrides)
        return {f"DROPBOX_{name}": value for name, value in raw.items() if value}
