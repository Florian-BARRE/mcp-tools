# ====== Code Summary ======
# Behaviour of Repository: projects are the root folders with a pyproject.toml; common is not a
# server.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import Repository


def test_projects_and_servers(tmp_path: Path):
    for name in ("common", "b-server", "a-server"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    repository = Repository(tmp_path)
    assert repository.projects() == ["a-server", "b-server", "common"]
    assert repository.servers() == ["a-server", "b-server"]
    assert repository.project_path("common") == tmp_path / "common"
    with pytest.raises(ValueError):
        repository.project_path("docs")


@pytest.mark.parametrize("name", ["calendar", "calendar-files", "a1-b2"])
def test_valid_names(name):
    assert Repository.is_project_name(name)


@pytest.mark.parametrize("name", ["", "Calendar", "cal_files", "-x", "x-", "a--b", "../x", "1x"])
def test_invalid_names(name):
    assert not Repository.is_project_name(name)


@pytest.mark.parametrize("name", ["x$(touch pwned)", "a b", "Server"])
def test_a_project_folder_with_an_invalid_name_fails(tmp_path: Path, name: str):
    (tmp_path / name).mkdir()
    (tmp_path / name / "pyproject.toml").write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        Repository(tmp_path).projects()
