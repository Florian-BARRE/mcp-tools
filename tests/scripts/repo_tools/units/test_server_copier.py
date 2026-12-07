# ====== Code Summary ======
# Behaviour of ServerCopier on a copy of the real template: every spelling renamed in paths and
# contents, no local state copied, invalid or existing names refused, a failed copy leaving nothing
# so that the same command can run again.

# ====== Standard Library Imports ======
import shutil
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import Repository, ServerCopier
from support.worlds import ROOT


@pytest.fixture
def repository(tmp_path: Path) -> Repository:
    shutil.copytree(
        ROOT / "server-template",
        tmp_path / "server-template",
        ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".ruff_cache"),
    )
    (tmp_path / "server-template" / ".env").write_text("SECRET=x", encoding="utf-8")
    return Repository(tmp_path)


def test_copy_renames_everything(repository: Repository):
    target = ServerCopier(repository).copy("calendar-files")
    files = [p for p in target.rglob("*") if p.is_file()]
    assert (target / "src" / "calendar_files" / "entrypoint.py").is_file()
    assert (
        target / "src" / "calendar_files" / "config" / "settings" / "calendar_files_settings.py"
    ).is_file()
    texts = "".join(p.read_text(encoding="utf-8") for p in files)
    for spelling in ("server-template", "server_template", "SERVER_TEMPLATE", "ServerTemplate"):
        assert spelling not in texts
    assert "class CalendarFilesProgram" in texts and "CALENDAR_FILES_PORT" in texts
    assert 'name = "calendar-files"' in (target / "pyproject.toml").read_text(encoding="utf-8")
    assert not (target / "uv.lock").exists() and not (target / ".env").exists()
    assert not any(part in (".venv", "__pycache__") for p in files for part in p.parts)


@pytest.mark.parametrize("name", ["common", "server-template", "Bad_Name", "../x", ""])
def test_refuses_invalid_names(repository: Repository, name):
    with pytest.raises(ValueError):
        ServerCopier(repository).copy(name)


def test_refuses_an_existing_folder(repository: Repository):
    (repository.root / "taken").mkdir()
    with pytest.raises(ValueError):
        ServerCopier(repository).copy("taken")


def test_a_failed_copy_leaves_nothing_and_can_run_again(
    repository: Repository, monkeypatch: pytest.MonkeyPatch
):
    real_write = Path.write_text
    calls = {"count": 0}

    def failing_write(self: Path, *args: object, **kwargs: object) -> int:
        calls["count"] += 1
        if calls["count"] == 3:
            raise OSError("disk full")
        return real_write(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", failing_write)
    with pytest.raises(OSError):
        ServerCopier(repository).copy("calendar-files")
    assert sorted(p.name for p in repository.root.iterdir()) == ["server-template"]
    monkeypatch.setattr(Path, "write_text", real_write)
    target = ServerCopier(repository).copy("calendar-files")
    assert (target / "pyproject.toml").is_file()
    assert sorted(p.name for p in repository.root.iterdir()) == [
        "calendar-files",
        "server-template",
    ]


def test_a_failed_reservation_step_leaves_nothing(
    repository: Repository, monkeypatch: pytest.MonkeyPatch
):
    def no_temp(*args: object, **kwargs: object) -> str:
        raise OSError("no space for a temporary folder")

    monkeypatch.setattr("tempfile.mkdtemp", no_temp)
    with pytest.raises(OSError):
        ServerCopier(repository).copy("calendar-files")
    assert sorted(p.name for p in repository.root.iterdir()) == ["server-template"]
    monkeypatch.undo()
    assert (ServerCopier(repository).copy("calendar-files") / "pyproject.toml").is_file()
