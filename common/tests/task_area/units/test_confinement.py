# ====== Code Summary ======
# Confinement of the task area under concurrent changes: a mount (bind mounts included) under a
# root, a hard link, a folder moved out of its root while a call runs, and the descriptors closed on
# every failure (repeated refusals and injected errors leave the descriptor count unchanged).

# ====== Standard Library Imports ======
import errno
import os
from collections.abc import Callable, Iterator
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, MountIdReader, Refusal, TaskDropArea, TaskOutbox

TASK = "task_1"
ROUNDS = 40


class ForeignMounts(MountIdReader):
    """Sees the inodes in `foreign` as another mount (a bind mount of the same filesystem)."""

    def __init__(self, foreign: set[int] | None = None) -> None:
        self.foreign = foreign if foreign is not None else set()

    def of(self, fd: int) -> int:
        return 2 if os.fstat(fd).st_ino in self.foreign else 1


class MovingMounts(MountIdReader):
    """Moves `folder` out of its root when the mount of a regular file is read (mid-read)."""

    def __init__(self, folder: Path, away: Path) -> None:
        self.folder, self.away = folder, away

    def of(self, fd: int) -> int:
        if os.path.isfile(f"/proc/self/fd/{fd}") and self.folder.exists():
            self.folder.rename(self.away)
        return 1


class FailingMounts(MountIdReader):
    """/proc gives no mount id after the root's."""

    def __init__(self) -> None:
        self.calls = 0

    def of(self, fd: int) -> int:
        self.calls += 1
        if self.calls > 1:
            raise Refusal(CommonCategory.DISK_ERROR)
        return 1


def _open_fds() -> int:
    return len(os.listdir("/proc/self/fd"))


def _refused(category: CommonCategory, call: Callable[[], object]) -> None:
    with pytest.raises(Refusal) as caught:
        call()
    assert caught.value.category is category


def _outbox(root: Path, mounts: MountIdReader | None = None) -> TaskOutbox:
    return TaskOutbox(root, max_file_bytes=100, max_total_bytes=100, max_files=3, mounts=mounts)


@pytest.fixture
def outbox_root(tmp_path: Path) -> Path:
    root = tmp_path / "outbox"
    (root / TASK / "docs").mkdir(parents=True)
    (root / TASK / "docs" / "a.txt").write_bytes(b"hello")
    return root


def test_the_real_reader_gives_a_mount_id_and_fails_closed(tmp_path: Path):
    fd = os.open(tmp_path, os.O_RDONLY)
    try:
        assert MountIdReader().of(fd) >= 0
    finally:
        os.close(fd)
    _refused(CommonCategory.DISK_ERROR, lambda: MountIdReader().of(fd))


def test_a_mount_under_a_root_is_refused(tmp_path: Path, outbox_root: Path):
    docs = outbox_root / TASK / "docs"
    mounts = ForeignMounts({docs.stat().st_ino})
    _refused(
        CommonCategory.BAD_PATH, lambda: _outbox(outbox_root, mounts).read(TASK, ["docs/a.txt"])
    )
    mounts.foreign = {(docs / "a.txt").stat().st_ino}
    _refused(
        CommonCategory.BAD_PATH, lambda: _outbox(outbox_root, mounts).read(TASK, ["docs/a.txt"])
    )
    drop = tmp_path / "drop"
    (drop / TASK / "sub").mkdir(parents=True)
    mounts.foreign = {(drop / TASK / "sub").stat().st_ino}
    area = TaskDropArea(drop, 100, mounts)
    _refused(CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "sub/x.txt", [b"x"]))
    assert not (drop / TASK / "sub" / "x.txt").exists()


def test_a_hard_link_is_not_read(tmp_path: Path, outbox_root: Path):
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"secret")
    os.link(secret, outbox_root / TASK / "linked.txt")
    _refused(CommonCategory.LINKED_FILE, lambda: _outbox(outbox_root).read(TASK, ["linked.txt"]))


def test_a_folder_moved_out_during_a_write_keeps_nothing(tmp_path: Path):
    drop = tmp_path / "drop"
    (drop / TASK / "sub").mkdir(parents=True)
    away = tmp_path / "away"

    def chunks() -> Iterator[bytes]:
        yield b"first"
        (drop / TASK / "sub").rename(away)
        yield b"second"

    area = TaskDropArea(drop, 100)
    _refused(CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "sub/x.txt", chunks()))
    assert list(away.iterdir()) == []
    assert area.write_new(TASK, "sub/x.txt", [b"again"]).size == 5


def test_a_folder_moved_out_during_a_read_is_refused(tmp_path: Path, outbox_root: Path):
    docs = outbox_root / TASK / "docs"
    mounts = MovingMounts(docs, tmp_path / "away")
    _refused(
        CommonCategory.BAD_PATH, lambda: _outbox(outbox_root, mounts).read(TASK, ["docs/a.txt"])
    )


def test_repeated_refusals_leak_no_descriptor(tmp_path: Path, outbox_root: Path):
    drop = tmp_path / "drop"
    drop.mkdir()
    os.symlink(tmp_path, outbox_root / TASK / "linkdir")
    os.link(outbox_root / TASK / "docs" / "a.txt", outbox_root / TASK / "twice.txt")
    area = TaskDropArea(drop, 4)
    area.write_new(TASK, "taken.txt", [b"x"])
    outbox = _outbox(outbox_root)
    calls: list[tuple[CommonCategory, Callable[[], object]]] = [
        (CommonCategory.BAD_PATH, lambda: outbox.read(TASK, ["linkdir/x/a.txt"])),
        (CommonCategory.NOT_A_FILE, lambda: outbox.read(TASK, ["docs"])),
        (CommonCategory.NOT_FOUND, lambda: outbox.read(TASK, ["docs/none.txt"])),
        (CommonCategory.LINKED_FILE, lambda: outbox.read(TASK, ["twice.txt"])),
        (CommonCategory.TOO_LARGE, lambda: area.write_new(TASK, "big.txt", [b"12345"])),
        (CommonCategory.ALREADY_EXISTS, lambda: area.write_new(TASK, "taken.txt", [b"y"])),
        (CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "taken.txt/x.txt", [b"y"])),
    ]
    before = _open_fds()
    for _ in range(ROUNDS):
        for category, call in calls:
            _refused(category, call)
    assert _open_fds() == before


def test_injected_failures_leak_no_descriptor(
    tmp_path: Path, outbox_root: Path, monkeypatch: pytest.MonkeyPatch
):
    drop = tmp_path / "drop"
    drop.mkdir()
    before = _open_fds()
    for _ in range(ROUNDS):
        area = TaskDropArea(drop, 100, FailingMounts())
        reader = _outbox(outbox_root, FailingMounts())
        _refused(CommonCategory.DISK_ERROR, lambda a=area: a.write_new(TASK, "a/b.txt", [b"x"]))
        _refused(CommonCategory.DISK_ERROR, lambda r=reader: r.read(TASK, ["docs/a.txt"]))

    def broken_fchmod(fd: int, mode: int) -> None:
        raise OSError(errno.EIO, "injected")

    monkeypatch.setattr(os, "fchmod", broken_fchmod)
    area = TaskDropArea(drop, 100)
    for _ in range(ROUNDS):
        _refused(CommonCategory.DISK_ERROR, lambda: area.write_new(TASK, "c.txt", [b"x"]))
    assert _open_fds() == before
    assert not (drop / TASK / "c.txt").exists()
