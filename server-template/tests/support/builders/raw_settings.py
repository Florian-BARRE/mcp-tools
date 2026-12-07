# ====== Code Summary ======
# RawSettings: builds a complete, valid raw environment of server-template on a test's temporary
# folder (drop and outbox roots made, the purge marker written), to change one variable at a time.

# ====== Standard Library Imports ======
from __future__ import annotations

from pathlib import Path

# ====== Third-Party Library Imports ======
from mcp_server_base import MARKER_NAME

KEY = "template-test-key-0123"


class RawSettings:
    """A valid raw environment under `base`.

    Args:
        base (Path): A temporary folder.
    """

    def __init__(self, base: Path) -> None:
        self.drop_root = base / "drop"
        self.outbox_root = base / "outbox"
        for root in (self.drop_root, self.outbox_root):
            root.mkdir(parents=True, exist_ok=True)
            (root / MARKER_NAME).write_text("", encoding="utf-8")

    def build(self, **overrides: str) -> dict[str, str]:
        """The raw settings, with `overrides` (variable suffix → value, '' to unset)."""
        raw = {
            "PORT": "8100",
            "MCP_TOKEN": KEY,
            "DROP_ROOT": str(self.drop_root),
            "OUTBOX_ROOT": str(self.outbox_root),
            "MAX_FILE_MB": "1",
        }
        raw.update(overrides)
        return {f"SERVER_TEMPLATE_{name}": value for name, value in raw.items() if value}
