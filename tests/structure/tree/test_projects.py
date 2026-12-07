# ====== Code Summary ======
# Structure guard: every project folder is a complete, autonomous uv project on the repository's one
# Python release, and every server can be built as an image. Targets a file forgotten when a project
# is added or a version bumped in one place only.

# ====== Standard Library Imports ======
import re
import tomllib

# ====== Third-Party Library Imports ======
import pytest
from support.worlds import ROOT, TrackedFiles

PYTHON = "3.15"
REQUIRES_PYTHON = ">=3.15,<3.16"
REQUIRED = (
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "README.md",
    "CHANGELOG.md",
    "docs/README.md",
)
SERVER_REQUIRED = (".env.example", "Dockerfile")
SEMVER = re.compile(r"\d+\.\d+\.\d+")
# A project's distribution is named like its folder, except: common (package role name) and dropbox,
# whose name `dropbox` is taken by the Dropbox SDK it depends on (uv refuses a self-dependency).
DISTRIBUTIONS = {"common": "mcp-server-base", "dropbox": "mcp-tools-dropbox"}
PROJECTS = sorted({path.split("/")[0] for path in TrackedFiles.matching("/pyproject.toml")})


def _pyproject(project: str) -> dict:
    return tomllib.loads(TrackedFiles.read(f"{project}/pyproject.toml"))


def test_the_projects_are_found():
    assert "common" in PROJECTS and "server-template" in PROJECTS


@pytest.mark.parametrize("project", PROJECTS)
def test_required_files(project):
    tracked = set(TrackedFiles.all())
    required = REQUIRED + (SERVER_REQUIRED if project != "common" else ())
    missing = [name for name in required if f"{project}/{name}" not in tracked]
    assert missing == [], f"{project} lacks {missing}: copy them from server-template"
    assert any(path.startswith(f"{project}/src/") for path in tracked)
    assert any(path.startswith(f"{project}/tests/") for path in tracked)


@pytest.mark.parametrize("project", PROJECTS)
def test_version_and_python(project):
    data = _pyproject(project)["project"]
    assert data["name"] == DISTRIBUTIONS.get(project, project)
    assert SEMVER.fullmatch(data["version"]), "version is X.Y.Z (the tag is <project>/vX.Y.Z)"
    assert data["requires-python"] == REQUIRES_PYTHON
    assert TrackedFiles.read(f"{project}/.python-version").strip() == PYTHON


@pytest.mark.parametrize("project", [name for name in PROJECTS if name != "common"])
def test_servers_depend_on_common_by_path(project):
    source = _pyproject(project)["tool"]["uv"]["sources"]["mcp-server-base"]
    assert source == {"path": "../common", "editable": True}
    assert f"{project} = " in TrackedFiles.read(f"{project}/pyproject.toml")


@pytest.mark.parametrize("project", [name for name in PROJECTS if name != "common"])
def test_dockerfile_uses_the_python_release(project):
    dockerfile = TrackedFiles.read(f"{project}/Dockerfile")
    assert f"ARG PYTHON_IMAGE=python:{PYTHON}." in dockerfile
    assert "uv sync --locked --no-dev --no-editable" in dockerfile
    assert "HEALTHCHECK" in dockerfile and "USER ${APP_UID}:${APP_GID}" in dockerfile


def test_no_project_without_its_folder_in_git():
    assert all((ROOT / project).is_dir() for project in PROJECTS)


def test_the_repository_scripts_run_on_the_same_python():
    # uv run --no-project picks this file: without it the scripts would run on the runner's Python.
    assert TrackedFiles.read(".python-version").strip() == PYTHON
