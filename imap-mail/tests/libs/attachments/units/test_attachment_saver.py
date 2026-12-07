# ====== Code Summary ======
# AttachmentSaver on a real drop area: files land in <drop_root>/<task>/<message folder>/; a second
# save is reported and never overwrites; another file of the same name gets " (2)"; a too large
# file is reported, not written; the task id is checked; names run out after a bound. A content
# already in the message folder under another name (two identical PDFs, or an earlier save) is
# reported as already saved, found without following a link nor reading a hard-linked file. The
# search is best-effort: past its bounds (the 51st candidate, the 501st entry) the file is saved
# with dedup "partial", never refused.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.attachments import (
    AttachmentCategory,
    AttachmentPart,
    AttachmentSaver,
    FileNamer,
    MessageFolderIndex,
    SaveStatus,
)
from imap_mail.libs.attachments import message_folder_index
from imap_mail.libs.attachments.attachment_saver import MAX_NAME_TRIES
from mcp_server_base import CommonCategory, Refusal, TaskDropArea

FOLDER = "2026-11-20 - CR - uid7"


def _part(name: str = "CR.pdf", payload: bytes = b"%PDF-1.7 a", index: int = 1) -> AttachmentPart:
    return AttachmentPart(index, name, "application/pdf", payload, False, "message")


def _saver(root: Path, max_bytes: int = 1000) -> AttachmentSaver:
    area = TaskDropArea(root, max_bytes)
    return AttachmentSaver(area, MessageFolderIndex(area, root, max_bytes), FileNamer(), max_bytes)


def test_files_land_in_the_task_and_message_folder(tmp_path: Path):
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part()])
    assert outcome.status is SaveStatus.SAVED
    assert outcome.relative_path == f"{FOLDER}/CR.pdf"
    assert outcome.local_path == tmp_path / "t1" / FOLDER / "CR.pdf"
    assert outcome.local_path.read_bytes() == b"%PDF-1.7 a"
    assert outcome.describe()["draft_path"] == f"drop/{FOLDER}/CR.pdf"
    assert outcome.describe()["dedup"] == "complete"


def test_a_second_save_is_reported_and_never_overwrites(tmp_path: Path):
    saver = _saver(tmp_path)
    saver.save("t1", FOLDER, [_part()])
    (again,) = saver.save("t1", FOLDER, [_part()])
    assert again.status is SaveStatus.ALREADY_SAVED
    (other,) = saver.save("t1", FOLDER, [_part(payload=b"%PDF-1.7 other")])
    assert other.status is SaveStatus.SAVED and other.relative_path == f"{FOLDER}/CR (2).pdf"
    assert (tmp_path / "t1" / FOLDER / "CR.pdf").read_bytes() == b"%PDF-1.7 a"


def test_a_folder_or_link_holding_the_name_is_skipped(tmp_path: Path):
    folder = tmp_path / "t1" / FOLDER
    (folder / "CR.pdf").mkdir(parents=True)
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part()])
    assert outcome.relative_path == f"{FOLDER}/CR (2).pdf"


def test_a_too_large_file_is_reported_not_written(tmp_path: Path):
    (outcome,) = _saver(tmp_path, max_bytes=5).save("t1", FOLDER, [_part()])
    assert outcome.status is SaveStatus.TOO_LARGE and outcome.local_path is None
    assert not (tmp_path / "t1" / FOLDER / "CR.pdf").exists()


def test_the_task_is_checked(tmp_path: Path):
    with pytest.raises(Refusal) as caught:
        _saver(tmp_path).save("../x", FOLDER, [_part()])
    assert caught.value.category is CommonCategory.BAD_TASK


def test_names_run_out_after_a_bound(tmp_path: Path):
    saver = _saver(tmp_path)
    for n in range(MAX_NAME_TRIES):
        saver.save("t1", FOLDER, [_part(payload=f"%PDF {n:02}".encode())])
    with pytest.raises(Refusal) as caught:
        saver.save("t1", FOLDER, [_part(payload=b"%PDF last")])
    assert caught.value.category is AttachmentCategory.NO_FREE_NAME


def test_two_identical_pdfs_under_different_names_are_saved_once(tmp_path: Path):
    first, second = _saver(tmp_path).save(
        "t1", FOLDER, [_part("CR.pdf", index=1), _part("Compte rendu.pdf", index=2)]
    )
    assert first.status is SaveStatus.SAVED
    assert second.status is SaveStatus.ALREADY_SAVED
    assert second.relative_path == f"{FOLDER}/CR.pdf"
    assert second.local_path == tmp_path / "t1" / FOLDER / "CR.pdf"
    assert sorted(p.name for p in (tmp_path / "t1" / FOLDER).iterdir()) == ["CR.pdf"]


def test_a_content_saved_earlier_under_another_name_is_found(tmp_path: Path):
    saver = _saver(tmp_path)
    saver.save("t1", FOLDER, [_part("CR.pdf")])
    (again,) = saver.save("t1", FOLDER, [_part("renamed.pdf")])
    assert again.status is SaveStatus.ALREADY_SAVED
    assert again.relative_path == f"{FOLDER}/CR.pdf"
    (same_size,) = saver.save("t1", FOLDER, [_part("other.pdf", payload=b"%PDF-1.7 b")])
    assert same_size.status is SaveStatus.SAVED


def test_links_in_the_message_folder_are_never_read_as_contents(tmp_path: Path):
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-1.7 a")
    folder = tmp_path / "t1" / FOLDER
    folder.mkdir(parents=True)
    (folder / "link.pdf").symlink_to(outside)
    (folder / "hard.pdf").hardlink_to(outside)
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part("CR.pdf")])
    assert outcome.status is SaveStatus.SAVED
    assert outcome.relative_path == f"{FOLDER}/CR.pdf"


def test_a_linked_message_folder_is_refused(tmp_path: Path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (tmp_path / "t1").mkdir()
    (tmp_path / "t1" / FOLDER).symlink_to(elsewhere)
    with pytest.raises(Refusal) as caught:
        _saver(tmp_path).save("t1", FOLDER, [_part()])
    assert caught.value.category is CommonCategory.BAD_PATH
    assert list(elsewhere.iterdir()) == []


def _same_size_files(root: Path, count: int) -> Path:
    folder = root / "t1" / FOLDER
    folder.mkdir(parents=True)
    for n in range(count):
        (folder / f"f{n:03}.pdf").write_bytes(f"%PDF-1.7 {n:03}".encode())
    return folder


def test_a_duplicate_past_the_50th_candidate_is_saved_with_a_partial_search(tmp_path: Path):
    folder = _same_size_files(tmp_path, 51)  # the content looked for is the 51st sorted name
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part("CR.pdf", payload=b"%PDF-1.7 050")])
    assert outcome.status is SaveStatus.SAVED
    assert outcome.describe()["dedup"] == "partial"
    assert outcome.relative_path == f"{FOLDER}/CR.pdf"
    assert (folder / "f050.pdf").read_bytes() == b"%PDF-1.7 050"  # nothing overwritten
    assert len(list(folder.iterdir())) == 52


def test_a_duplicate_within_the_50_candidates_is_still_found(tmp_path: Path):
    _same_size_files(tmp_path, 50)
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part("CR.pdf", payload=b"%PDF-1.7 049")])
    assert outcome.status is SaveStatus.ALREADY_SAVED
    assert outcome.relative_path == f"{FOLDER}/f049.pdf"


def test_a_folder_past_the_listing_bound_saves_with_a_partial_search(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(message_folder_index, "MAX_LISTED_ENTRIES", 5)
    _same_size_files(tmp_path, 6)
    (outcome,) = _saver(tmp_path).save("t1", FOLDER, [_part("CR.pdf", payload=b"%PDF-1.7 new")])
    assert outcome.status is SaveStatus.SAVED
    assert outcome.describe()["dedup"] == "partial"
