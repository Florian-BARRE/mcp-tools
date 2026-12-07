# ====== Code Summary ======
# Behaviour of TaskOutbox: only regular files of <root>/<task>/ are read, never through a link,
# never from another task, with the count, each size and the total bounded.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, TaskOutbox

TASK = "task_1"


def _outbox(root: Path, **limits) -> TaskOutbox:
    values = {"max_file_bytes": 10, "max_total_bytes": 14, "max_files": 3}
    values.update(limits)
    return TaskOutbox(root, **values)


def _refused(category, call):
    with pytest.raises(Refusal) as caught:
        call()
    assert caught.value.category is category


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / TASK / "docs").mkdir(parents=True)
    (tmp_path / TASK / "a.txt").write_bytes(b"hello")
    (tmp_path / TASK / "docs" / "b.txt").write_bytes(b"world!")
    return tmp_path


def test_reads_the_asked_files_in_order(root: Path):
    files = _outbox(root).read(TASK, ["docs/b.txt", "a.txt"])
    assert [(f.relative_path, f.name, f.data) for f in files] == [
        ("docs/b.txt", "b.txt", b"world!"),
        ("a.txt", "a.txt", b"hello"),
    ]
    assert _outbox(root).folder_path(TASK) == root / TASK


def test_limits(root: Path):
    (root / TASK / "big.bin").write_bytes(b"x" * 11)
    _refused(CommonCategory.TOO_MANY_FILES, lambda: _outbox(root).read(TASK, ["a.txt"] * 4))
    _refused(CommonCategory.TOO_LARGE, lambda: _outbox(root).read(TASK, ["big.bin"]))
    _refused(
        CommonCategory.TOO_LARGE, lambda: _outbox(root).read(TASK, ["a.txt", "a.txt", "a.txt"])
    )


def test_missing_and_not_regular(root: Path):
    _refused(CommonCategory.NOT_FOUND, lambda: _outbox(root).read(TASK, ["none.txt"]))
    _refused(CommonCategory.NOT_FOUND, lambda: _outbox(root).read(TASK, ["nodir/a.txt"]))
    _refused(CommonCategory.NOT_FOUND, lambda: _outbox(root).read("other_task", ["a.txt"]))
    _refused(CommonCategory.NOT_A_FILE, lambda: _outbox(root).read(TASK, ["docs"]))
    os.mkfifo(root / TASK / "pipe")
    _refused(CommonCategory.NOT_A_FILE, lambda: _outbox(root).read(TASK, ["pipe"]))


def test_links_are_refused_not_followed(root: Path, tmp_path_factory):
    secret = tmp_path_factory.mktemp("elsewhere") / "secret.txt"
    secret.write_bytes(b"secret")
    os.symlink(secret, root / TASK / "link.txt")
    os.symlink(secret.parent, root / TASK / "linkdir")
    _refused(CommonCategory.BAD_PATH, lambda: _outbox(root).read(TASK, ["link.txt"]))
    _refused(CommonCategory.BAD_PATH, lambda: _outbox(root).read(TASK, ["linkdir/secret.txt"]))


def test_bad_arguments(root: Path):
    _refused(CommonCategory.BAD_TASK, lambda: _outbox(root).read("..", ["a.txt"]))
    _refused(CommonCategory.BAD_PATH, lambda: _outbox(root).read(TASK, ["../task_1/a.txt"]))
    _refused(
        CommonCategory.BAD_PATH, lambda: _outbox(root).read(TASK, [str(root / TASK / "a.txt")])
    )
