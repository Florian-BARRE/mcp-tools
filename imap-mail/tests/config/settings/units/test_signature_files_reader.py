# ====== Code Summary ======
# SignatureFilesReader: no folder set gives no signature; a folder gives signature.html, the
# optional signature.txt and the other files as images; a missing html, a link, too many or too
# large files, a missing folder are problems named by variable, never quoting a path or content.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.config import SIGNATURE_DIR_NAME
from imap_mail.config.settings import SignatureFilesReader


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "signature-x7"
    folder.mkdir()
    (folder / "signature.html").write_text("<p>Prénom Nom</p>", encoding="utf-8")
    (folder / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\nlogo")
    return folder


def test_no_folder_no_signature():
    reader = SignatureFilesReader({})
    assert reader.read() is None and reader.problems == []


def test_the_files_are_read(tmp_path: Path):
    folder = _folder(tmp_path)
    (folder / "signature.txt").write_text("Prénom Nom\n", encoding="utf-8")
    (folder / ".hidden").write_text("x", encoding="utf-8")
    files = SignatureFilesReader({SIGNATURE_DIR_NAME: str(folder)}).read()
    assert files is not None and files.html == "<p>Prénom Nom</p>"
    assert files.text == "Prénom Nom\n" and [name for name, _ in files.images] == ["logo.png"]


@pytest.mark.parametrize("change", ["no_html", "link", "too_many", "too_large", "missing"])
def test_problems_quote_nothing(tmp_path: Path, change):
    folder = _folder(tmp_path)
    if change == "no_html":
        (folder / "signature.html").unlink()
    elif change == "link":
        (folder / "other.png").symlink_to(folder / "logo.png")
    elif change == "too_many":
        for n in range(20):
            (folder / f"{n}.png").write_bytes(b"x")
    elif change == "too_large":
        (folder / "big.png").write_bytes(b"x" * (256 * 1024 + 1))
    elif change == "missing":
        folder = tmp_path / "nope-x7"
    reader = SignatureFilesReader({SIGNATURE_DIR_NAME: str(folder)})
    assert reader.read() is None
    (problem,) = reader.problems
    assert problem.startswith(SIGNATURE_DIR_NAME + " ") and "x7" not in problem
