# ====== Code Summary ======
# ServerImageLayout reads a server's files: a `smoke` stage is found in its Dockerfile (any case,
# never a stage merely named like it), and an outbox from its .env.example's <PREFIX>OUTBOX_ROOT.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import ServerImageLayout


def _server(tmp_path: Path, dockerfile: str, env: str) -> Path:
    folder = tmp_path / "x-files"
    folder.mkdir()
    (folder / "Dockerfile").write_text(dockerfile, encoding="utf-8")
    (folder / ".env.example").write_text(env, encoding="utf-8")
    return folder


def test_a_smoke_stage_and_an_outbox(tmp_path: Path):
    folder = _server(
        tmp_path,
        "FROM base AS build\nFROM runtime as smoke\nFROM base AS runtime\n",
        "X_FILES_DROP_ROOT=\nX_FILES_OUTBOX_ROOT=\n",
    )
    layout = ServerImageLayout.read(folder)
    assert layout == ServerImageLayout(smoke_stage=True, has_outbox=True)
    assert layout.build_target() == ["--target", "smoke"]


@pytest.mark.parametrize(
    "dockerfile",
    ["FROM base AS runtime\n", "FROM base AS smoke-test\n", "# FROM x AS smoke\n", ""],
)
def test_no_smoke_stage_builds_the_default(tmp_path: Path, dockerfile: str):
    layout = ServerImageLayout.read(_server(tmp_path, dockerfile, ""))
    assert layout.smoke_stage is False and layout.build_target() == []


def test_a_server_without_outbox(tmp_path: Path):
    folder = _server(tmp_path, "", "X_FILES_DROP_ROOT=\n# X_FILES_OUTBOX_ROOT is not read\n")
    assert ServerImageLayout.read(folder).has_outbox is False
