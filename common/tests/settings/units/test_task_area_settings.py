# ====== Code Summary ======
# Behaviour of TaskAreaSettings.read: with and without an outbox, limits in bytes, the purge roots.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import ConfigError, SettingsChecker, TaskAreaSettings


def test_drop_only(tmp_path: Path):
    checker = SettingsChecker({"X_DROP_ROOT": str(tmp_path), "X_MAX_FILE_MB": "2"})
    settings = TaskAreaSettings.read(checker, "X_", with_outbox=False)
    checker.raise_if_problems()
    assert settings.outbox_root is None
    assert settings.roots == (tmp_path,)
    assert settings.max_file_bytes == 2 * 1024 * 1024
    assert settings.max_files == 10


def test_with_outbox(tmp_path: Path):
    outbox = tmp_path / "outbox"
    outbox.mkdir()
    checker = SettingsChecker({"X_DROP_ROOT": str(tmp_path), "X_OUTBOX_ROOT": str(outbox)})
    settings = TaskAreaSettings.read(checker, "X_", with_outbox=True)
    checker.raise_if_problems()
    assert settings.roots == (tmp_path, outbox)


def test_outbox_required_when_asked(tmp_path: Path):
    checker = SettingsChecker({"X_DROP_ROOT": str(tmp_path)})
    TaskAreaSettings.read(checker, "X_", with_outbox=True)
    with pytest.raises(ConfigError) as caught:
        checker.raise_if_problems()
    assert caught.value.problems == ["X_OUTBOX_ROOT is missing"]
