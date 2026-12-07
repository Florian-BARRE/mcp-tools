# ====== Code Summary ======
# Behaviour of ServerSettings.read: defaults, the rotation key, and a key never shown by repr.

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import ConfigError, ServerSettings, SettingsChecker


def test_defaults_and_required_values():
    checker = SettingsChecker({"X_PORT": "8100", "X_MCP_TOKEN": "key-one"})
    settings = ServerSettings.read(checker, "X_")
    checker.raise_if_problems()
    assert settings.host == "127.0.0.1"
    assert settings.port == 8100
    assert settings.mcp_keys == ("key-one",)
    assert settings.allowed_hosts == ("127.0.0.1", "localhost")
    assert "key-one" not in repr(settings)


def test_rotation_key_is_accepted_after_the_current_one():
    checker = SettingsChecker({"X_PORT": "1", "X_MCP_TOKEN": "a", "X_MCP_TOKEN_NEXT": "b"})
    assert ServerSettings.read(checker, "X_").mcp_keys == ("a", "b")


def test_missing_port_and_key_are_both_reported():
    checker = SettingsChecker({})
    ServerSettings.read(checker, "X_")
    with pytest.raises(ConfigError) as caught:
        checker.raise_if_problems()
    assert caught.value.problems == [
        "X_MCP_TOKEN is missing (or X_MCP_TOKEN_FILE)",
        "X_PORT is missing",
    ]
