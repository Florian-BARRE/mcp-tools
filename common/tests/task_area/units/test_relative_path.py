# ====== Code Summary ======
# Behaviour of RelativePath: a plain relative path is accepted; anything that could climb out, hide
# or overflow is refused before any file access (fail-closed table).

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, RelativePath


def test_accepts_a_plain_path():
    path = RelativePath.parse("reports/2026/summary.pdf")
    assert path.parts == ("reports", "2026", "summary.pdf")
    assert path.name == "summary.pdf"
    assert path.folders == ("reports", "2026")
    assert str(path) == "reports/2026/summary.pdf"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "/etc/passwd",
        "../x",
        "a/../b",
        "a/./b",
        "a//b",
        "a/",
        ".env",
        "a/.git/config",
        "a\\b",
        "a\0b",
        "x" * 513,
        "/".join(["d"] * 17),
        None,
        3,
    ],
)
def test_refuses_anything_else(raw):
    with pytest.raises(Refusal) as caught:
        RelativePath.parse(raw)
    assert caught.value.category is CommonCategory.BAD_PATH
