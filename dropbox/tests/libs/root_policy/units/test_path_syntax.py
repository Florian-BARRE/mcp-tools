# ====== Code Summary ======
# Behaviour of PathSyntax: plain absolute Dropbox paths are kept (without their trailing '/'),
# every other shape is refused before Dropbox is asked.

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.libs.public_models import DropboxCategory
from dropbox_server.libs.root_policy import MAX_PATH_LENGTH, PathSyntax
from mcp_server_base import Refusal


@pytest.mark.parametrize(
    ("given", "normal"), [("", ""), ("/", ""), ("/A/b/", "/A/b"), ("/Été", "/Été")]
)
def test_normalize_keeps_plain_paths(given: str, normal: str):
    assert PathSyntax.normalize(given) == normal
    assert PathSyntax.is_valid(given)


@pytest.mark.parametrize(
    "given",
    [
        "A/b",
        "/A//b",
        "/A/../B",
        "/A/./b",
        "id:abc",
        "rev:0123",
        "ns:12/x",
        "/A\nb",
        "/A\x7fb",
        "/" + "a" * MAX_PATH_LENGTH,
    ],
)
def test_normalize_refuses_other_shapes(given: str):
    with pytest.raises(Refusal) as refused:
        PathSyntax.normalize(given)
    assert refused.value.category is DropboxCategory.BAD_PATH
    assert not PathSyntax.is_valid(given)
