# ====== Code Summary ======
# ServerImageLayout: what an image smoke test needs to know of a server, read from its files
# without running anything: whether its Dockerfile declares a `smoke` stage (built instead of the
# production stage, which stays last), and whether it reads an outbox (its .env.example declares
# `<PREFIX>OUTBOX_ROOT`): a server without one keeps its task folders in the drop root only.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

# ====== Constants ======
SMOKE_STAGE: Final[str] = "smoke"
_SMOKE_FROM: Final[re.Pattern[str]] = re.compile(
    rf"^\s*FROM\s+\S+\s+AS\s+{SMOKE_STAGE}\s*$", re.IGNORECASE | re.MULTILINE
)


@dataclass(frozen=True)
class ServerImageLayout:
    """The image facts of one server.

    Attributes:
        smoke_stage (bool): The Dockerfile declares a stage named `smoke`.
        has_outbox (bool): The server reads an outbox root.
    """

    smoke_stage: bool
    has_outbox: bool

    @staticmethod
    def _text(path: Path) -> str:
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    @classmethod
    def read(cls, server_dir: Path) -> ServerImageLayout:
        """Read the layout of the server in `server_dir` (its folder name is its name)."""
        prefix = server_dir.name.replace("-", "_").upper()
        outbox = re.compile(rf"^\s*{prefix}_OUTBOX_ROOT\s*=", re.MULTILINE)
        return cls(
            smoke_stage=bool(_SMOKE_FROM.search(cls._text(server_dir / "Dockerfile"))),
            has_outbox=bool(outbox.search(cls._text(server_dir / ".env.example"))),
        )

    def build_target(self) -> list[str]:
        """The `docker build` options choosing the stage to test."""
        return ["--target", SMOKE_STAGE] if self.smoke_stage else []
