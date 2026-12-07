# ====== Code Summary ======
# The smoke calls file is checked whole before anything happens: every path is <task>/<names>
# inside its task (no absolute path, '..', hidden part, backslash or bad task id), the schema is
# exact, and a refused file stops the image check before docker runs. The workspace walks the
# paths without following links.

# ====== Standard Library Imports ======
import io
import json
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import ImageSmokeTest, Narrator, Repository, SmokeCalls, SmokeWorkspace

GOOD = {
    "outbox_files": {"smoke/in.txt": "x"},
    "calls": [{"tool": "t", "arguments": {}, "result_contains": "x"}],
    "drop_files": {"smoke/notes/a.txt": "y"},
}


class RecordingRunner:
    """A CommandRunner double: records every command, runs none."""

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path, **kwargs: object) -> bool:
        self.commands.append(arguments)
        return True

    def output(self, arguments: list[str], cwd: Path, timeout: int = 60) -> str | None:
        self.commands.append(arguments)
        return ""


def test_a_good_file_is_read():
    calls = SmokeCalls.parse(GOOD)
    assert calls.outbox_files == {"smoke/in.txt": "x"} and len(calls.calls) == 1


@pytest.mark.parametrize(
    "path",
    [
        "/etc/passwd", "../x.txt", "smoke/../../x", "smoke/./x", "smoke", "smoke/", "smoke//x",
        "smoke/.hidden", "smoke\\x", "bad task/x", "smoke/x\x00", "smoke_stale/x", "smoke/~x",
        "a/b/c/d/e/f/g/h/i",
    ],
)  # fmt: skip
@pytest.mark.parametrize("key", ["outbox_files", "drop_files"])
def test_paths_outside_their_task_are_refused(path: str, key: str):
    with pytest.raises(ValueError):
        SmokeCalls.parse({**GOOD, key: {path: "x"}})


@pytest.mark.parametrize(
    "raw",
    [
        [], {"other": 1}, {"outbox_files": []}, {"outbox_files": {"smoke/a": 1}},
        {"calls": {}}, {"calls": [{"tool": "t", "arguments": {}}]},
        {"calls": [{"tool": "t", "arguments": [], "result_contains": ""}]},
        {"calls": [{"tool": "t", "arguments": {}, "result_contains": "", "extra": 1}]},
    ],
)  # fmt: skip
def test_the_schema_is_exact(raw: object):
    with pytest.raises(ValueError):
        SmokeCalls.parse(raw)


def test_a_bad_file_stops_the_check_before_docker(tmp_path: Path):
    for name in ("common", "x-server"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "x-server" / "docker").mkdir()
    bad = {**GOOD, "drop_files": {"../../etc/x": "y"}}
    (tmp_path / "x-server" / "docker" / "smoke_calls.json").write_text(json.dumps(bad), "utf-8")
    runner = RecordingRunner()
    smoke = ImageSmokeTest(Repository(tmp_path), runner, Narrator("t", io.StringIO()), 1000)
    with pytest.raises(ValueError):
        smoke.check("x-server")
    assert runner.commands == []


def test_the_workspace_never_follows_a_link(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    space = SmokeWorkspace(work, RecordingRunner(), "image", 10001, 1000)
    (work / "drop" / "smoke").mkdir(parents=True)
    os.symlink(outside, work / "drop" / "smoke" / "linked")
    os.symlink(outside / "secret.txt", work / "drop" / "smoke" / "file.txt")
    (work / "drop" / "smoke" / "dir.txt").mkdir()
    assert space.drop_text("smoke/linked/secret.txt") is None
    assert space.drop_text("smoke/file.txt") is None
    assert space.drop_text("smoke/dir.txt") is None
    (work / "drop" / "smoke" / "ok.txt").write_text("fine", encoding="utf-8")
    assert space.drop_text("smoke/ok.txt") == "fine"
    with pytest.raises(ValueError):
        space.drop_text("../outside/secret.txt")
