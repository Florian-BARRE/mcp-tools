# ====== Code Summary ======
# ImageSmokeTest builds a server's `smoke` stage when its Dockerfile declares one, and the default
# (production) stage otherwise; nothing is run for real (a recording runner).

# ====== Standard Library Imports ======
import io
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import ImageSmokeTest, Narrator, Repository


class RecordingRunner:
    """A CommandRunner double: records every command, runs none, gives no output."""

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path, **kwargs: object) -> bool:
        self.commands.append(arguments)
        return True

    def output(self, arguments: list[str], cwd: Path, timeout: int = 60) -> str | None:
        self.commands.append(arguments)
        return None


@pytest.mark.parametrize(
    ("dockerfile", "target"),
    [("FROM a AS runtime\nFROM runtime AS smoke\n", ["--target", "smoke"]), ("FROM a\n", [])],
)
def test_the_build_targets_the_smoke_stage_when_there_is_one(tmp_path: Path, dockerfile, target):
    for name in ("common", "x-server"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "x-server" / "Dockerfile").write_text(dockerfile, encoding="utf-8")
    runner = RecordingRunner()
    smoke = ImageSmokeTest(Repository(tmp_path), runner, Narrator("t", io.StringIO()), 1000)
    assert smoke.check("x-server") is False  # the recorded run gives no port: it stops there
    build = runner.commands[0]
    assert build[:2] == ["docker", "build"]
    tag_index = build.index("-t")
    assert build[tag_index + 2 : tag_index + 2 + len(target)] == target
    assert ("--target" in build) is bool(target)
