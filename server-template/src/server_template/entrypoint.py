# ====== Code Summary ======
# The `server-template` command, the composition root: it reads RUNTIME_CONFIG once, checks it,
# builds the objects bottom-up and hands them to the shared command line (serve | check | health |
# purge).

# ====== Standard Library Imports ======
from __future__ import annotations

import sys
from collections.abc import Mapping
from importlib.metadata import version
from pathlib import Path

# ====== Third-Party Library Imports ======
from mcp_server_base import (
    LogSetup,
    ServerCli,
    ServerProgram,
    ServerSettings,
    TaskDropArea,
    TaskOutbox,
    ToolSet,
)

# ====== Local Project Imports ======
from .config import RUNTIME_CONFIG, ServerTemplateSettings, ServerTemplateSettingsBuilder
from .libs.notes import NoteStore
from .tools import NoteTools

NAME = "server-template"


class ServerTemplateProgram(ServerProgram):
    """server-template, as the shared command line runs it.

    Args:
        raw (Mapping[str, str]): The raw settings (`RUNTIME_CONFIG.to_dict()`; a dict in tests).
    """

    _raw: Mapping[str, str]
    _settings: ServerTemplateSettings | None

    def __init__(self, raw: Mapping[str, str]) -> None:
        self._raw = raw
        self._settings = None

    # =======================
    #   Private Methods
    # =======================
    @property
    def _checked(self) -> ServerTemplateSettings:
        if self._settings is None:
            raise RuntimeError("load_settings() must succeed first")
        return self._settings

    # =======================
    #   Public Methods
    # =======================
    @property
    def name(self) -> str:
        """The command's name."""
        return NAME

    @property
    def version(self) -> str:
        """The installed version."""
        return version(NAME)

    def load_settings(self) -> None:
        """Check the raw settings once."""
        self._settings = ServerTemplateSettingsBuilder().build(self._raw)

    def server_settings(self) -> ServerSettings:
        """The HTTP settings."""
        return self._checked.server

    def task_roots(self) -> tuple[Path, ...]:
        """The drop and outbox roots."""
        return self._checked.task_area.roots

    def tool_sets(self) -> list[ToolSet]:
        """Build the tools, bottom-up: task folders, then the store, then the tools."""
        area = self._checked.task_area
        outbox_root = area.outbox_root
        if outbox_root is None:  # read with_outbox=True: the builder refused a missing outbox
            raise RuntimeError("the outbox root is required")
        store = NoteStore(
            TaskDropArea(area.drop_root, area.max_file_bytes),
            TaskOutbox(
                outbox_root,
                max_file_bytes=area.max_file_bytes,
                max_total_bytes=area.max_total_bytes,
                max_files=area.max_files,
            ),
        )
        return [NoteTools(store, str(outbox_root))]


def main(argv: list[str] | None = None) -> int:
    """Run the command line; returns the process exit code."""
    program = ServerTemplateProgram(RUNTIME_CONFIG.to_dict())
    return ServerCli(program, log_setup=LogSetup()).run(argv)


if __name__ == "__main__":
    sys.exit(main())
