# ====== Code Summary ======
# DraftFileReader on real task folders: files of the task's outbox and drop folder are read; the
# area prefix is mandatory; another task, '..', absolute paths, links (file or folder), hard links,
# FIFOs and folders are refused; types are an allowlist checked against the content; only images
# go inline; count, size and total are bounded; the count never passes the fixed ceiling of ten,
# attachments and inline images together; refusals never carry a path.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import DraftCategory, DraftFileReader, DraftLimits
from imap_mail.libs.drafts.draft_file_reader import MAX_DRAFT_FILES
from mcp_server_base import CommonCategory, Refusal

PNG = b"\x89PNG\r\n\x1a\nimage"
PDF = b"%PDF-1.7 devis"


@pytest.fixture
def roots(tmp_path: Path) -> tuple[Path, Path]:
    outbox, drop = tmp_path / "outbox", tmp_path / "drop"
    (outbox / "t1").mkdir(parents=True)
    (drop / "t1" / "msg").mkdir(parents=True)
    (outbox / "t1" / "schema-1.png").write_bytes(PNG)
    (outbox / "t1" / "Devis.pdf").write_bytes(PDF)
    (drop / "t1" / "msg" / "CR.pdf").write_bytes(b"%PDF-1.7 cr")
    (outbox / "t2").mkdir()
    (outbox / "t2" / "other.pdf").write_bytes(PDF)
    return outbox, drop


def _reader(roots, max_file=1000, max_total=2000, max_files=4) -> DraftFileReader:
    outbox, drop = roots
    return DraftFileReader(outbox, drop, DraftLimits(max_file, max_total, max_files))


def _refused(reader, attachments=(), inline=(), task="t1"):
    with pytest.raises(Refusal) as caught:
        reader.read(task, list(attachments), list(inline))
    return caught.value.category


def test_files_of_the_outbox_and_the_drop_folder_are_read(roots):
    files, images = _reader(roots).read(
        "t1", ["outbox/Devis.pdf", "drop/msg/CR.pdf"], ["outbox/schema-1.png"]
    )
    assert [f.filename for f in files] == ["Devis.pdf", "CR.pdf"]
    assert files[1].data == b"%PDF-1.7 cr" and files[1].path == "drop/msg/CR.pdf"
    assert images[0].cid == "schema-1.png" and images[0].kind.mime == "image/png"
    assert "data" not in files[0].describe()


@pytest.mark.parametrize(
    "path",
    ["Devis.pdf", "/outbox/Devis.pdf", "outbox", "Outbox/Devis.pdf", "../outbox/Devis.pdf", ""],
)
def test_the_area_prefix_is_mandatory(roots, path):
    assert _refused(_reader(roots), [path]) is DraftCategory.BAD_AREA


@pytest.mark.parametrize(
    "path", ["outbox/../t2/other.pdf", "outbox//Devis.pdf", "outbox/./Devis.pdf", "drop/.x.pdf"]
)
def test_paths_stay_inside_the_task_folder(roots, path):
    assert _refused(_reader(roots), [path]) is CommonCategory.BAD_PATH


def test_another_task_and_a_bad_task_are_refused(roots):
    assert _refused(_reader(roots), ["outbox/other.pdf"]) is CommonCategory.NOT_FOUND
    assert _refused(_reader(roots), ["outbox/Devis.pdf"], task="../t2") is CommonCategory.BAD_TASK


def test_no_link_is_followed_file_or_folder(roots, tmp_path: Path):
    outbox, _ = roots
    secret = tmp_path / "secret.pdf"
    secret.write_bytes(PDF)
    (outbox / "t1" / "link.pdf").symlink_to(secret)
    (outbox / "t1" / "dir").symlink_to(tmp_path)
    reader = _reader(roots)
    assert _refused(reader, ["outbox/link.pdf"]) in {
        CommonCategory.BAD_PATH,
        CommonCategory.NOT_A_FILE,
    }
    assert _refused(reader, ["outbox/dir/secret.pdf"]) is CommonCategory.BAD_PATH


def test_a_hard_link_a_folder_and_a_fifo_are_not_read(roots):
    outbox, _ = roots
    os.link(outbox / "t1" / "Devis.pdf", outbox / "t1" / "hard.pdf")
    (outbox / "t1" / "folder.pdf").mkdir()
    os.mkfifo(outbox / "t1" / "fifo.pdf")
    reader = _reader(roots)
    assert _refused(reader, ["outbox/hard.pdf"]) is CommonCategory.LINKED_FILE
    assert _refused(reader, ["outbox/folder.pdf"]) is CommonCategory.NOT_A_FILE
    assert _refused(reader, ["outbox/fifo.pdf"]) is CommonCategory.NOT_A_FILE


def test_types_are_an_allowlist_checked_against_the_content(roots):
    outbox, _ = roots
    (outbox / "t1" / "run.exe").write_bytes(b"MZ")
    (outbox / "t1" / "fake.pdf").write_bytes(b"MZ\x90")
    reader = _reader(roots)
    assert _refused(reader, ["outbox/run.exe"]) is DraftCategory.FILE_TYPE_REFUSED
    assert _refused(reader, ["outbox/fake.pdf"]) is DraftCategory.CONTENT_MISMATCH
    assert _refused(reader, [], ["outbox/Devis.pdf"]) is DraftCategory.NOT_INLINE_IMAGE


def test_sizes_count_and_total_are_bounded(roots):
    outbox, _ = roots
    (outbox / "t1" / "big.pdf").write_bytes(b"%PDF-" + b"x" * 600)
    (outbox / "t1" / "big2.pdf").write_bytes(b"%PDF-" + b"y" * 600)
    assert _refused(_reader(roots, max_file=100), ["outbox/big.pdf"]) is CommonCategory.TOO_LARGE
    total = _refused(_reader(roots, max_total=800), ["outbox/big.pdf", "outbox/big2.pdf"])
    assert total is DraftCategory.TOTAL_TOO_LARGE
    many = ["outbox/Devis.pdf"] * 3
    assert _refused(_reader(roots, max_files=2), many) is CommonCategory.TOO_MANY_FILES


def test_the_ceiling_of_ten_files_is_fixed(roots):
    assert MAX_DRAFT_FILES == 10
    for count in (0, 11):
        with pytest.raises(ValueError):
            DraftLimits(1000, 2000, count)


def test_attachments_and_inline_images_count_together_against_the_ceiling(roots):
    outbox, _ = roots
    images = [f"outbox/img-{n}.png" for n in range(5)]
    for path in images:
        (outbox / "t1" / path.removeprefix("outbox/")).write_bytes(PNG)
    reader = _reader(roots, max_total=100_000, max_files=MAX_DRAFT_FILES)
    files, inline = reader.read("t1", ["outbox/Devis.pdf"] * 6, images[:4])
    assert (len(files), len(inline)) == (6, 4)
    refused = _refused(reader, ["outbox/Devis.pdf"] * 6, images)
    assert refused is CommonCategory.TOO_MANY_FILES


def test_two_inline_images_cannot_share_a_name(roots):
    outbox, drop = roots
    (drop / "t1" / "msg" / "schema-1.png").write_bytes(PNG)
    refused = _refused(_reader(roots), [], ["outbox/schema-1.png", "drop/msg/schema-1.png"])
    assert refused is DraftCategory.DUPLICATE_INLINE


def test_refusals_carry_no_path(roots):
    with pytest.raises(Refusal) as caught:
        _reader(roots).read("t1", ["outbox/missing-SECRET.pdf"], [])
    assert "SECRET" not in caught.value.public_text()
    assert str(roots[0]) not in caught.value.public_text()
