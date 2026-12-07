# ====== Code Summary ======
# RawSettings: builds a complete, valid raw environment of imap-mail on a test's temporary folder
# (drop and outbox roots made, the purge marker written, a fake account), to change one variable at
# a time.

# ====== Standard Library Imports ======
from __future__ import annotations

from pathlib import Path

# ====== Third-Party Library Imports ======
from mcp_server_base import MARKER_NAME

KEY = "imap-mail-test-key-0123"
# A fake password: it must never appear in an answer, an error or a log.
PASSWORD = "fake-imap-password-SENTINEL"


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
        """The raw settings, with `overrides` (full variable name → value, '' to unset)."""
        raw = {
            "IMAP_MAIL_PORT": "8100",
            "IMAP_MAIL_MCP_TOKEN": KEY,
            "IMAP_MAIL_DROP_ROOT": str(self.drop_root),
            "IMAP_MAIL_OUTBOX_ROOT": str(self.outbox_root),
            "IMAP_MAIL_MAX_FILE_MB": "1",
            "IMAP_MAIL_ACCOUNT_HOST": "imap.example.com",
            "IMAP_MAIL_ACCOUNT_USER": "owner@example.com",
            "IMAP_MAIL_ACCOUNT_PASSWORD": PASSWORD,
            "IMAP_MAIL_FROM_ADDRESS": "Owner <owner@example.com>",
        }
        raw.update(overrides)
        return {name: value for name, value in raw.items() if value}
