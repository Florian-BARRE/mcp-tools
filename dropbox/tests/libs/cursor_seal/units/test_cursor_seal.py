# ====== Code Summary ======
# Behaviour of CursorSeal: a cursor opens only with the key that sealed it, unchanged, and gives
# back its folder; forged, foreign, oversized or spliced cursors are refused.

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.libs.cursor_seal import MAX_SEALED_LENGTH, CursorSeal
from dropbox_server.libs.public_models import DropboxCategory
from mcp_server_base import Refusal


def _refused(seal: CursorSeal, sealed: str) -> None:
    with pytest.raises(Refusal) as refused:
        seal.open(sealed)
    assert refused.value.category is DropboxCategory.BAD_CURSOR


def test_a_sealed_cursor_opens_to_its_folder():
    seal = CursorSeal()
    assert seal.open(seal.seal("/clients", "AAB-raw")) == ("/clients", "AAB-raw")


@pytest.mark.parametrize(
    "forged", ["AAB-raw", "c1.x.y.z", "", "c1." + "a" * MAX_SEALED_LENGTH, "c2.a.b.c"]
)
def test_foreign_or_malformed_cursors_are_refused(forged: str):
    _refused(CursorSeal(), forged)


def test_a_non_ascii_cursor_is_refused_as_bad_cursor():
    seal = CursorSeal(b"k" * 32)
    parts = seal.seal("/clients", "raw").split(".")
    _refused(seal, ".".join([*parts[:3], "é" * len(parts[3])]))
    _refused(seal, "c1.é.x.y")


def test_a_cursor_of_another_process_or_folder_is_refused():
    _refused(CursorSeal(), CursorSeal().seal("/clients", "raw"))
    seal = CursorSeal(b"k" * 32)
    parts = seal.seal("/clients", "raw").split(".")
    other = seal.seal("/private", "raw").split(".")
    _refused(seal, ".".join([parts[0], other[1], parts[2], parts[3]]))
