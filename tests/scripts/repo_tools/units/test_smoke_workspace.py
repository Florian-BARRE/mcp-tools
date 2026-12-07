# ====== Code Summary ======
# SmokeWorkspace lays the stale task where the server's purge looks for it: in the outbox, or in
# the drop root for a server without outbox, and checks that same root after the purge.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import SmokeWorkspace


class RecordingRunner:
    """A CommandRunner double: records every command, runs none."""

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path, **kwargs: object) -> bool:
        self.commands.append(arguments)
        return True


@pytest.mark.parametrize(("stale_in_drop", "root"), [(False, "outbox"), (True, "drop")])
def test_the_stale_task_is_laid_and_checked_in_the_purged_root(
    tmp_path: Path, stale_in_drop: bool, root: str
):
    space = SmokeWorkspace(tmp_path, RecordingRunner(), "image", 10001, 1000, stale_in_drop)
    assert space.prepare("key", {})
    other = "outbox" if root == "drop" else "drop"
    assert (tmp_path / root / "smoke_stale" / "old.txt").is_file()
    assert not (tmp_path / other / "smoke_stale").exists()
    assert space.stale_task_removed() is False
    (tmp_path / root / "smoke_stale" / "old.txt").unlink()
    (tmp_path / root / "smoke_stale").rmdir()
    assert space.stale_task_removed() is True
