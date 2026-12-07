# ====== Code Summary ======
# Confinement and limits of the purge: a task folder replaced, written, grown or moved between the
# scan and the removal is left (and data outside the root kept), a mount under a task is never
# entered, a hard link only loses its name, and the depth, the entries of a run, the listing of a
# root and the errors of a root are bounded and counted.

# ====== Standard Library Imports ======
import os
from collections.abc import Callable
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, MountIdReader, Refusal, TaskPurger
from mcp_server_base.purge.task_tree_remover import TaskTreeRemover
from mcp_server_base.purge.task_tree_scanner import TaskTreeScanner
from mcp_server_base.purge.tree_snapshot import TreeChangedError, TreeSnapshot
from support.builders import TaskTree

NOW = 2_000_000_000.0
DAY = 86_400
OLD = 100 * DAY


class InodeMounts(MountIdReader):
    """Mount 1 for everything; inodes in `foreign` on mount 2; `on_call` runs on each call."""

    def __init__(self) -> None:
        self.foreign: set[int] = set()
        self.on_call: Callable[[int], None] | None = None

    def of(self, fd: int) -> int:
        if self.on_call is not None:
            self.on_call(os.fstat(fd).st_ino)
        return 2 if os.fstat(fd).st_ino in self.foreign else 1


class BrokenMounts(MountIdReader):
    """/proc unavailable."""

    def of(self, fd: int) -> int:
        raise Refusal(CommonCategory.DISK_ERROR)


def _stale_tree(tmp_path: Path) -> TaskTree:
    tree = TaskTree(tmp_path / "drop")
    tree.file("t/a.txt", age_s=OLD, now=NOW)
    tree.file("t/sub/b.txt", age_s=OLD, now=NOW)
    tree.age("t/sub", OLD, NOW)
    return tree


def _outside(tmp_path: Path) -> Path:
    outside = tmp_path / "outside"
    outside.mkdir(exist_ok=True)
    (outside / "keep.txt").write_text("keep", encoding="utf-8")
    return outside


class _Root:
    """A scanned task of a root, ready to be removed by hand."""

    def __init__(self, root: Path, mounts: MountIdReader) -> None:
        self.fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        self.remover = TaskTreeRemover(mounts, 1, os.readlink(f"/proc/self/fd/{self.fd}"))
        self.scanner = TaskTreeScanner(mounts, 1, 32)

    def scan(self, name: str) -> TreeSnapshot:
        return self.scanner.scan(self.fd, name, 1000)[0]

    def close(self) -> None:
        os.close(self.fd)


@pytest.fixture
def mounts() -> InodeMounts:
    return InodeMounts()


def _purger(*roots: Path, **kwargs) -> TaskPurger:
    return TaskPurger(roots, now=lambda: NOW, **kwargs)


def test_a_task_replaced_by_another_real_folder_is_left(tmp_path: Path, mounts: InodeMounts):
    tree = _stale_tree(tmp_path)
    outside = _outside(tmp_path)
    root = _Root(tree.root, mounts)
    snapshot = root.scan("t")
    (tree.root / "t").rename(tmp_path / "moved")
    outside.rename(tree.root / "t")
    with pytest.raises(TreeChangedError):
        root.remover.remove(root.fd, "t", snapshot)
    root.close()
    assert (tree.root / "t" / "keep.txt").read_text(encoding="utf-8") == "keep"


@pytest.mark.parametrize("change", ["write", "add", "remove"])
def test_a_task_changed_after_its_scan_is_left(tmp_path: Path, mounts: InodeMounts, change: str):
    tree = _stale_tree(tmp_path)
    root = _Root(tree.root, mounts)
    snapshot = root.scan("t")
    if change == "write":
        (tree.root / "t" / "sub" / "b.txt").write_bytes(b"new")
    elif change == "add":
        (tree.root / "t" / "sub" / "c.txt").write_bytes(b"new")
    else:
        (tree.root / "t" / "a.txt").unlink()
    with pytest.raises(TreeChangedError):
        root.remover.remove(root.fd, "t", snapshot)
    root.close()
    assert (tree.root / "t" / "sub").is_dir()


def test_a_folder_moved_out_during_the_removal_keeps_its_content(
    tmp_path: Path, mounts: InodeMounts
):
    tree = _stale_tree(tmp_path)
    tree.file("t/sub/deeper/c.txt", age_s=OLD, now=NOW)
    tree.age("t/sub/deeper", OLD, NOW)
    tree.age("t/sub", OLD, NOW)
    root = _Root(tree.root, mounts)
    snapshot = root.scan("t")
    sub_ino = (tree.root / "t" / "sub").stat().st_ino

    def move_sub(ino: int) -> None:
        if ino == sub_ino and (tree.root / "t" / "sub").exists():
            (tree.root / "t" / "sub").rename(tmp_path / "away")

    mounts.on_call = move_sub
    with pytest.raises(TreeChangedError):
        root.remover.remove(root.fd, "t", snapshot)
    root.close()
    assert (tmp_path / "away" / "b.txt").exists()
    assert (tmp_path / "away" / "deeper" / "c.txt").exists()


def test_a_mount_under_a_task_is_never_entered(tmp_path: Path, mounts: InodeMounts):
    tree = _stale_tree(tmp_path)
    mounts.foreign = {(tree.root / "t" / "sub").stat().st_ino}
    report = _purger(tree.root, mounts=mounts).purge(days=1)
    assert report.changed == 1 and report.removed == 0
    assert (tree.root / "t" / "sub" / "b.txt").exists()


def test_a_hard_link_loses_only_its_name(tmp_path: Path):
    tree = _stale_tree(tmp_path)
    outside = _outside(tmp_path)
    os.link(outside / "keep.txt", tree.root / "t" / "link.txt")
    os.utime(outside / "keep.txt", (NOW - OLD,) * 2)
    tree.age("t/link.txt", OLD, NOW)
    assert _purger(tree.root).purge(days=1).removed == 1
    assert (outside / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_a_deep_tree_is_left_without_recursion_error(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    fd = os.open(tree.root, os.O_RDONLY | os.O_DIRECTORY)
    for name in ["t"] + ["d"] * 1500:
        os.mkdir(name, dir_fd=fd)
        child = os.open(name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)
        os.close(fd)
        fd = child
    os.close(fd)
    report = _purger(tree.root).purge(days=1)
    assert report.too_large == 1 and (tree.root / "t" / "d").is_dir()
    assert _purger(tree.root, max_depth=2).purge(days=1).too_large == 1


def test_the_run_and_the_root_listing_are_bounded(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    for task in ("t1", "t2", "t3"):
        tree.file(f"{task}/a", age_s=OLD, now=NOW)
        tree.file(f"{task}/b", age_s=OLD, now=NOW)
        tree.age(f"{task}/a", OLD, NOW)
    report = _purger(tree.root, max_run_entries=5).purge(days=1)
    assert (report.removed, report.deferred, report.succeeded) == (1, 2, False)
    report = _purger(tree.root, max_tasks=1).purge(days=1)
    assert report.deferred == 1 and report.succeeded is False


def test_a_failing_root_is_counted_and_the_next_one_handled(tmp_path: Path):
    tree = _stale_tree(tmp_path)
    broken = TaskPurger((tree.root,), now=lambda: NOW, mounts=BrokenMounts()).purge(days=1)
    assert broken.roots_failed == 1 and broken.succeeded is False
    assert (tree.root / "t").exists()
    other = TaskTree(tmp_path / "outbox")
    other.file("u/a", age_s=OLD, now=NOW)
    if os.geteuid() == 0:
        pytest.skip("root reads any folder")
    (tree.root / "t" / "sub").chmod(0o000)
    try:
        report = _purger(tree.root, other.root).purge(days=1)
    finally:
        (tree.root / "t" / "sub").chmod(0o755)
    assert (report.failed, report.removed) == (1, 1)
    assert not (other.root / "u").exists()


def test_late_failures_are_debited_from_the_run(tmp_path: Path, mounts: InodeMounts):
    tree = TaskTree(tmp_path / "drop")
    for task in ("t1", "t2", "t3", "t4"):
        for number in range(10):
            tree.file(f"{task}/f{number}", age_s=OLD, now=NOW)
        (tree.root / task / "z").mkdir()
        mounts.foreign.add((tree.root / task / "z").stat().st_ino)  # fails after 11 entries
        tree.age(f"{task}/f0", OLD, NOW)
    report = _purger(tree.root, mounts=mounts, max_run_entries=30).purge(days=1)
    # t1 and t2 fail late (11 entries each, debited), t3 gets the last 8 and runs out, t4 waits.
    assert (report.changed, report.deferred, report.removed) == (2, 2, 0)
    assert report.succeeded is False


def _files_under(path: Path) -> list[str]:
    return sorted(str(p.relative_to(path)) for p in path.rglob("*") if p.is_file())


def _on_opening(mounts: InodeMounts, folder: Path, action: Callable[[], None]) -> None:
    """Run `action` once, when the purge reads the mount of `folder` for the second time
    (the first is its scan, the second its removal)."""
    target = folder.stat().st_ino
    seen = {"count": 0}

    def hook(ino: int) -> None:
        if ino == target:
            seen["count"] += 1
            if seen["count"] == 2:
                action()

    mounts.on_call = hook


def test_a_folder_swapped_for_a_symlink_never_leads_outside(tmp_path: Path, mounts: InodeMounts):
    tree = _stale_tree(tmp_path)
    outside = _outside(tmp_path)
    sub = tree.root / "t" / "sub"

    def swap() -> None:
        sub.rename(tree.root / "t" / "moved")
        os.symlink(outside, sub)

    _on_opening(mounts, tree.root / "t", swap)
    report = _purger(tree.root, mounts=mounts).purge(days=1)
    assert report.removed == 0 and report.changed == 1
    assert _files_under(outside) == ["keep.txt"]


def test_a_task_moved_out_of_the_root_is_not_touched(tmp_path: Path, mounts: InodeMounts):
    tree = _stale_tree(tmp_path)
    away = tmp_path / "outside_task"
    _on_opening(mounts, tree.root / "t" / "sub", lambda: (tree.root / "t").rename(away))
    report = _purger(tree.root, mounts=mounts).purge(days=1)
    assert report.removed == 0 and report.changed == 1
    assert _files_under(away) == ["a.txt", "sub/b.txt"]


def test_a_root_renamed_and_replaced_by_a_symlink_is_not_followed(
    tmp_path: Path, mounts: InodeMounts
):
    tree = _stale_tree(tmp_path)
    decoy = tmp_path / "decoy"
    (decoy / "t" / "sub").mkdir(parents=True)
    (decoy / "t" / "a.txt").write_text("decoy", encoding="utf-8")

    def replace_root() -> None:
        tree.root.rename(tmp_path / "renamed_root")
        os.symlink(decoy, tree.root)

    _on_opening(mounts, tree.root / "t", replace_root)
    report = _purger(tree.root, mounts=mounts).purge(days=1)
    assert report.removed == 0
    assert _files_under(decoy) == ["t/a.txt"] and (decoy / "t" / "sub").is_dir()


def test_a_scan_exactly_at_the_limit_leaves_no_budget_to_remove(tmp_path: Path):
    tree = TaskTree(tmp_path / "drop")
    for number in range(10):
        tree.file(f"t/f{number}", age_s=OLD, now=NOW)
    tree.age("t/f0", OLD, NOW)
    report = _purger(tree.root, max_run_entries=10).purge(days=1)
    assert (report.removed, report.deferred, report.too_large) == (0, 1, 0)
    assert len(list((tree.root / "t").iterdir())) == 10
    report = _purger(tree.root, max_run_entries=20).purge(days=1)
    assert report.removed == 1 and not (tree.root / "t").exists()
