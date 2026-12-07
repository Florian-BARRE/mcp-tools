# ====== Code Summary ======
# Behaviour of TaskDropArea: files land in <root>/<task>/..., never over an existing entry, never
# through a link, bounded in size, and a failed write leaves nothing behind.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, TaskDropArea

TASK = "task_1"


def _refused(category, call):
    with pytest.raises(Refusal) as caught:
        call()
    assert caught.value.category is category


def _entries(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def test_writes_into_the_task_folder(tmp_path: Path):
    area = TaskDropArea(tmp_path, max_file_bytes=100)
    written = area.write_new(TASK, "mail/report.pdf", [b"ab", b"cd"])
    assert written.local_path == tmp_path / TASK / "mail" / "report.pdf"
    assert written.local_path.read_bytes() == b"abcd"
    assert written.describe() == {
        "local_path": str(tmp_path / TASK / "mail" / "report.pdf"),
        "relative_path": "mail/report.pdf",
        "size": 4,
    }
    assert area.folder_path(TASK) == tmp_path / TASK


def test_never_overwrites(tmp_path: Path):
    area = TaskDropArea(tmp_path, max_file_bytes=100)
    area.write_new(TASK, "a.txt", [b"first"])
    _refused(CommonCategory.ALREADY_EXISTS, lambda: area.write_new(TASK, "a.txt", [b"second"]))
    assert (tmp_path / TASK / "a.txt").read_bytes() == b"first"


def test_too_large_leaves_nothing(tmp_path: Path):
    area = TaskDropArea(tmp_path, max_file_bytes=3)
    _refused(CommonCategory.TOO_LARGE, lambda: area.write_new(TASK, "big.bin", [b"ab", b"cd"]))
    assert _entries(tmp_path) == [TASK]


def test_a_failing_content_check_leaves_nothing(tmp_path: Path):
    def chunks():
        yield b"partial"
        raise Refusal(CommonCategory.DISK_ERROR)

    area = TaskDropArea(tmp_path, max_file_bytes=100)
    _refused(CommonCategory.DISK_ERROR, lambda: area.write_new(TASK, "x.bin", chunks()))
    assert _entries(tmp_path) == [TASK]


def test_bad_task_and_bad_path_touch_nothing(tmp_path: Path):
    area = TaskDropArea(tmp_path, max_file_bytes=100)
    _refused(CommonCategory.BAD_TASK, lambda: area.write_new("../x", "a", [b""]))
    _refused(CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "../a", [b""]))
    assert _entries(tmp_path) == []


def test_a_linked_folder_is_refused_not_followed(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    (root / TASK).mkdir(parents=True)
    os.symlink(outside, root / TASK / "sub")
    area = TaskDropArea(root, max_file_bytes=100)
    _refused(CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "sub/a.txt", [b"x"]))
    assert list(outside.iterdir()) == []


def test_a_linked_task_folder_is_refused(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    os.symlink(outside, root / TASK)
    area = TaskDropArea(root, max_file_bytes=100)
    _refused(CommonCategory.BAD_PATH, lambda: area.write_new(TASK, "a.txt", [b"x"]))
    assert list(outside.iterdir()) == []


def test_an_unusable_root_is_a_disk_error(tmp_path: Path):
    area = TaskDropArea(tmp_path / "missing", max_file_bytes=100)
    _refused(CommonCategory.DISK_ERROR, lambda: area.write_new(TASK, "a.txt", [b"x"]))


def test_open_existing(tmp_path: Path):
    area = TaskDropArea(tmp_path, max_file_bytes=100)
    with area.open_existing(TASK, "a.txt") as handle:
        assert handle is None
    area.write_new(TASK, "a.txt", [b"same"])
    with area.open_existing(TASK, "a.txt") as handle:
        assert handle is not None and handle.read() == b"same"
    (tmp_path / TASK / "folder").mkdir()
    with pytest.raises(Refusal) as caught, area.open_existing(TASK, "folder"):
        pass
    assert caught.value.category is CommonCategory.NOT_A_FILE
    os.symlink(tmp_path / TASK / "a.txt", tmp_path / TASK / "link")
    with pytest.raises(Refusal) as caught, area.open_existing(TASK, "link"):
        pass
    assert caught.value.category is CommonCategory.NOT_A_FILE
