# ====== Code Summary ======
# Behaviour of TaskPurger: only stale task folders of a marked root are removed; fresh folders,
# other names, files, links and unmarked roots are never touched, and links inside a task are not
# followed.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import MARKER_NAME, TaskPurger
from support.builders import TaskTree

NOW = 2_000_000_000.0
DAY = 86_400


def _purger(*roots: Path, **kwargs) -> TaskPurger:
    return TaskPurger(roots, now=lambda: NOW, **kwargs)


def test_removes_stale_and_keeps_fresh(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    tree.file("old_task/a.txt", age_s=10 * DAY, now=NOW)
    tree.file("new_task/a.txt", age_s=1 * DAY, now=NOW)
    report = _purger(tree.root).purge(days=7)
    assert not (tree.root / "old_task").exists()
    assert (tree.root / "new_task" / "a.txt").exists()
    assert (report.removed, report.kept, report.succeeded) == (1, 1, True)
    assert (tree.root / MARKER_NAME).exists()


def test_one_fresh_file_deep_inside_keeps_the_task(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    tree.file("t/old.txt", age_s=30 * DAY, now=NOW)
    tree.file("t/sub/deep/new.txt", age_s=DAY, now=NOW)
    tree.age("t/sub/deep", 30 * DAY, NOW)
    os.utime(tree.root / "t/sub/deep/new.txt", (NOW - DAY, NOW - DAY))
    report = _purger(tree.root).purge(days=7)
    assert report.kept == 1 and (tree.root / "t").exists()


def test_unmarked_root_is_never_touched(tmp_path: Path):
    tree = TaskTree(tmp_path / "attachments", marked=False)
    tree.file("old_task/a.txt", age_s=100 * DAY, now=NOW)
    report = _purger(tree.root, tmp_path / "missing").purge(days=1)
    assert (tree.root / "old_task" / "a.txt").exists()
    assert report.roots_skipped == 2 and report.succeeded is False


def test_marker_must_be_a_regular_file(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop", marked=False)
    (tree.root / MARKER_NAME).mkdir()
    tree.file("old_task/a.txt", age_s=100 * DAY, now=NOW)
    assert _purger(tree.root).purge(days=1).roots_skipped == 1
    assert (tree.root / "old_task").exists()


def test_other_entries_are_ignored(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep", encoding="utf-8")
    tree = TaskTree(tmp_path / "drop")
    tree.file("loose-file.txt", age_s=100 * DAY, now=NOW)
    tree.file(".hidden/a", age_s=100 * DAY, now=NOW)
    tree.file("bad name/a", age_s=100 * DAY, now=NOW)
    os.symlink(outside, tree.root / "linked_task")
    os.utime(tree.root / "linked_task", (NOW - 100 * DAY,) * 2, follow_symlinks=False)
    report = _purger(tree.root).purge(days=1)
    assert report.ignored == 5  # the marker, the file, .hidden, "bad name", the link
    assert (outside / "keep.txt").exists()
    assert (tree.root / ".hidden" / "a").exists() and (tree.root / "bad name" / "a").exists()


def test_links_inside_a_stale_task_are_not_followed(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep", encoding="utf-8")
    tree = TaskTree(tmp_path / "drop")
    tree.file("t/a.txt", age_s=100 * DAY, now=NOW)
    os.symlink(outside, tree.root / "t" / "link")
    os.utime(tree.root / "t" / "link", (NOW - 100 * DAY,) * 2, follow_symlinks=False)
    tree.age("t/a.txt", 100 * DAY, NOW)
    assert _purger(tree.root).purge(days=1).removed == 1
    assert (outside / "keep.txt").exists()


def test_a_task_with_too_many_entries_is_left(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    for number in range(5):
        tree.file(f"t/f{number}", age_s=100 * DAY, now=NOW)
    tree.age("t/f0", 100 * DAY, NOW)
    report = _purger(tree.root, max_entries=3).purge(days=1)
    assert report.too_large == 1 and (tree.root / "t").exists()


def test_days_must_be_positive(tmp_path: Path):
    with pytest.raises(ValueError):
        _purger(tmp_path).purge(days=0)
