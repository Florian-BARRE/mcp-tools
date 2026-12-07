# ====== Code Summary ======
# MessageFolderIndex: finds a content in a message folder whatever its name, reads only plain
# files of a wanted size, never follows a link, and bounds both the listing and the reads; a
# search a bound cut short says it is partial.

# ====== Standard Library Imports ======
import hashlib
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.attachments import FolderContents, MessageFolderIndex, message_folder_index
from mcp_server_base import CommonCategory, Refusal, TaskDropArea

FOLDER = "2026-11-20 - CR - uid7"


def _index(root: Path, max_bytes: int = 1000) -> MessageFolderIndex:
    return MessageFolderIndex(TaskDropArea(root, max_bytes), root, max_bytes)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _folder(root: Path) -> Path:
    folder = root / "t1" / FOLDER
    folder.mkdir(parents=True)
    return folder


def test_a_content_is_found_whatever_its_name(tmp_path: Path):
    folder = _folder(tmp_path)
    (folder / "b.pdf").write_bytes(b"same")
    (folder / "a.pdf").write_bytes(b"same")
    (folder / "c.pdf").write_bytes(b"diff")
    found = _index(tmp_path).find("t1", FOLDER, [4])
    assert found.complete
    assert found.paths == {_sha(b"same"): f"{FOLDER}/a.pdf", _sha(b"diff"): f"{FOLDER}/c.pdf"}


def test_only_files_of_a_wanted_size_are_read(tmp_path: Path):
    folder = _folder(tmp_path)
    (folder / "a.pdf").write_bytes(b"12345")
    assert _index(tmp_path).find("t1", FOLDER, [4]) == FolderContents()


def test_a_missing_folder_holds_nothing(tmp_path: Path):
    assert _index(tmp_path).find("t1", FOLDER, [4]) == FolderContents()


def test_hidden_entries_folders_and_links_are_skipped(tmp_path: Path):
    folder = _folder(tmp_path)
    outside = tmp_path / "secret"
    outside.write_bytes(b"same")
    (folder / ".hidden").write_bytes(b"same")
    (folder / "sub").mkdir()
    (folder / "link").symlink_to(outside)
    (folder / "hard").hardlink_to(outside)
    assert _index(tmp_path).find("t1", FOLDER, [4]) == FolderContents()


def test_the_listing_and_the_reads_are_bounded(tmp_path: Path, monkeypatch):
    folder = _folder(tmp_path)
    for n in range(30):
        (folder / f"f{n:02}.bin").write_bytes(f"{n:04}".encode())
    assert _index(tmp_path).find("t1", FOLDER, [4]).complete
    monkeypatch.setattr(message_folder_index, "MAX_HASHED_FILES", 5)
    hashed = _index(tmp_path).find("t1", FOLDER, [4])
    assert len(hashed.paths) == 5 and not hashed.complete
    monkeypatch.setattr(message_folder_index, "MAX_HASHED_FILES", 50)
    monkeypatch.setattr(message_folder_index, "MAX_LISTED_ENTRIES", 3)
    listed = _index(tmp_path).find("t1", FOLDER, [4])
    assert len(listed.paths) == 3 and not listed.complete


def test_sizes_above_the_file_limit_are_never_looked_for(tmp_path: Path):
    folder = _folder(tmp_path)
    (folder / "big.bin").write_bytes(b"x" * 20)
    assert _index(tmp_path, max_bytes=10).find("t1", FOLDER, [20]) == FolderContents()


def test_the_task_and_folder_are_checked(tmp_path: Path):
    for task, folder, category in [
        ("../x", FOLDER, CommonCategory.BAD_TASK),
        ("t1", "../x", CommonCategory.BAD_PATH),
    ]:
        with pytest.raises(Refusal) as caught:
            _index(tmp_path).find(task, folder, [4])
        assert caught.value.category is category
