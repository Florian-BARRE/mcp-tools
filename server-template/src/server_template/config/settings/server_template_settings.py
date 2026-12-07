# ====== Code Summary ======
# ServerTemplateSettings: the checked settings of server-template, built from the raw strings of
# RUNTIME_CONFIG by ServerTemplateSettingsBuilder, which reports every problem at once.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import ServerSettings, SettingsChecker, TaskAreaSettings

# ====== Constants ======
PREFIX: Final[str] = "SERVER_TEMPLATE_"


@dataclass(frozen=True)
class ServerTemplateSettings:
    """Everything server-template needs.

    Attributes:
        server (ServerSettings): Address, port, bearer keys, allowed hosts.
        task_area (TaskAreaSettings): The drop and outbox roots and their limits.
    """

    server: ServerSettings
    task_area: TaskAreaSettings


class ServerTemplateSettingsBuilder:
    """Build ServerTemplateSettings from raw strings."""

    def build(self, raw: Mapping[str, str]) -> ServerTemplateSettings:
        """Check the raw settings.

        Args:
            raw (Mapping[str, str]): Variable name to raw value (`RUNTIME_CONFIG.to_dict()`).

        Returns:
            ServerTemplateSettings: The checked settings.

        Raises:
            ConfigError: Every problem, by variable name and fixed reason.
        """
        checker = SettingsChecker(raw)
        server = ServerSettings.read(checker, PREFIX)
        task_area = TaskAreaSettings.read(checker, PREFIX, with_outbox=True)
        checker.raise_if_problems()
        return ServerTemplateSettings(server=server, task_area=task_area)
