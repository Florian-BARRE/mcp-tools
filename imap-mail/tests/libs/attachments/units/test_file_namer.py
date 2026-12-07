# ====== Code Summary ======
# FileNamer: sender names cannot escape the folder, hide a file or break it; the message folder is
# "<date> - <subject> - uid<uid>"; candidates count up from " (2)". Multibyte names, subjects
# and collisions stay within 255 bytes per component, cut on a character boundary, extension kept.

# ====== Standard Library Imports ======
from datetime import datetime

# ====== Third-Party Library Imports ======
from imap_mail.libs.attachments import FileNamer
from imap_mail.libs.attachments.file_namer import (
    MAX_COMPONENT_BYTES,
    MAX_NAME_BYTES,
    MAX_NAME_CHARS,
)
from mcp_server_base import RelativePath

NAMER = FileNamer()


def test_sender_names_cannot_escape_or_hide():
    for raw in ["../../etc/passwd", ".bashrc", "a/b\\c:d*e?.pdf", "\x00\x1fx.pdf", " .. ", ""]:
        name = NAMER.file_name(raw)
        RelativePath.parse(f"folder/{name}")  # a plain, visible, single part
        assert "/" not in name and not name.startswith(".")


def test_long_names_keep_their_extension():
    name = NAMER.file_name("x" * 400 + ".pdf")
    assert len(name) == MAX_NAME_CHARS and name.endswith(".pdf")


def test_message_folder():
    assert (
        NAMER.message_folder(datetime(2026, 11, 20), "Re: CR copil", "2819")
        == "2026-11-20 - Re_ CR copil - uid2819"
    )
    assert NAMER.message_folder(None, "", "1") == "sans-date - sans objet - uid1"
    RelativePath.parse(NAMER.message_folder(None, "../" * 100, "1") + "/a.pdf")


def test_candidates():
    assert list(NAMER.candidates("a.pdf", 3)) == ["a.pdf", "a (2).pdf", "a (3).pdf"]
    assert list(NAMER.candidates("README", 2)) == ["README", "README (2)"]


def _size(name: str) -> int:
    return len(name.encode("utf-8"))


def test_a_cjk_name_is_bounded_in_bytes_and_keeps_its_extension():
    name = NAMER.file_name("報" * 100 + ".pdf")  # 304 bytes: too long for any file system
    assert name.endswith(".pdf") and set(name[:-4]) == {"報"}
    assert _size(name) <= MAX_NAME_BYTES


def test_four_byte_characters_are_never_cut_in_half():
    for raw in ["😀" * 200 + ".docx", "a" + "😀" * 200, "é" * 300 + ".txt"]:
        name = NAMER.file_name(raw)
        assert _size(name) <= MAX_NAME_BYTES
        name.encode("utf-8").decode("utf-8")  # whole characters only
        RelativePath.parse(f"folder/{name}")


def test_collisions_of_a_long_multibyte_name_stay_within_the_limit():
    name = NAMER.file_name("報" * 100 + ".pdf")
    names = list(NAMER.candidates(name, 50))
    assert len(set(names)) == 50
    assert all(_size(n) <= MAX_COMPONENT_BYTES and n.endswith(".pdf") for n in names)
    assert names[49].endswith(" (50).pdf")
    # A name already at the component limit makes room for the suffix by shortening its stem.
    full = "報" * 83 + ".pdf"  # 253 bytes
    assert all(_size(n) <= MAX_COMPONENT_BYTES for n in NAMER.candidates(full, 50))


def test_a_multibyte_subject_keeps_the_folder_within_the_limit():
    for subject in ["😀" * 80, "報" * 200, "Ré: " + "é" * 200]:
        folder = NAMER.message_folder(datetime(2026, 11, 20), subject, "4294967295")
        assert _size(folder) <= MAX_COMPONENT_BYTES and folder.endswith(" - uid4294967295")
        folder.encode("utf-8").decode("utf-8")
        RelativePath.parse(f"{folder}/a.pdf")


def test_multibyte_names_are_written_to_disk(tmp_path):
    folder = NAMER.message_folder(None, "😀" * 80, "1")
    path = tmp_path / folder
    path.mkdir()
    name = NAMER.file_name("報" * 100 + ".pdf")
    for candidate in NAMER.candidates(name, 50):
        (path / candidate).write_bytes(b"x")  # no ENAMETOOLONG
    assert len(list(path.iterdir())) == 50
