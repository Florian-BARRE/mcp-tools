# ====== Code Summary ======
# Behaviour of ServerTemplateSettingsBuilder: a valid environment gives typed settings; a broken one
# is refused with every problem named, never a value.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import ConfigError
from server_template.config import ServerTemplateSettingsBuilder
from support.builders import KEY, RawSettings


def test_valid_environment(tmp_path: Path):
    raw = RawSettings(tmp_path)
    settings = ServerTemplateSettingsBuilder().build(raw.build())
    assert settings.server.port == 8100
    assert settings.server.mcp_keys == (KEY,)
    assert settings.task_area.roots == (raw.drop_root, raw.outbox_root)
    assert settings.task_area.max_file_bytes == 1024 * 1024
    assert KEY not in repr(settings)


def test_every_problem_is_named_without_its_value(tmp_path: Path):
    raw = RawSettings(tmp_path).build(PORT="eighty", MCP_TOKEN="", DROP_ROOT="/nonexistent-x")
    with pytest.raises(ConfigError) as caught:
        ServerTemplateSettingsBuilder().build(raw)
    assert caught.value.problems == [
        "SERVER_TEMPLATE_MCP_TOKEN is missing (or SERVER_TEMPLATE_MCP_TOKEN_FILE)",
        "SERVER_TEMPLATE_PORT must be a positive whole number",
        "SERVER_TEMPLATE_DROP_ROOT is not a writable folder",
    ]
    assert "eighty" not in str(caught.value) and "nonexistent-x" not in str(caught.value)
