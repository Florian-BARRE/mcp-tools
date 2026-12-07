# ====== Code Summary ======
# FileKind: picked by extension (case ignored), checked against the content's first bytes or as
# clean UTF-8 text; only images may go inline.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import FileKind


@pytest.mark.parametrize(
    ("name", "kind"),
    [("a.PDF", FileKind.PDF), ("b.jpeg", FileKind.JPEG), ("c.Docx", FileKind.DOCX)],
)
def test_kind_by_extension(name, kind):
    assert FileKind.from_name(name) is kind


@pytest.mark.parametrize("name", ["a.exe", "a.html", "a.svg", "noext", "a.pdf.sh"])
def test_other_extensions_are_not_allowed(name):
    assert FileKind.from_name(name) is None


def test_content_must_match():
    assert FileKind.PDF.matches(b"%PDF-1.7")
    assert not FileKind.PDF.matches(b"MZ\x90\x00")
    assert FileKind.WEBP.matches(b"RIFF\x00\x00\x00\x00WEBPVP8")
    assert not FileKind.WEBP.matches(b"RIFF\x00\x00\x00\x00WAVE")
    assert FileKind.TXT.matches("é".encode())
    assert not FileKind.TXT.matches(b"a\x00b")
    assert not FileKind.CSV.matches(b"\xff\xfe")


def test_only_images_go_inline():
    assert {kind for kind in FileKind if kind.inline_ok} == {
        FileKind.PNG,
        FileKind.JPEG,
        FileKind.GIF,
        FileKind.WEBP,
    }
