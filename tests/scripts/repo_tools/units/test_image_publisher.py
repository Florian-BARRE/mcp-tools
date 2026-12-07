# ====== Code Summary ======
# Behaviour of ImagePublisher.parse: only a `<server>/vX.Y.Z` tag of an existing server whose
# version matches is published.

# ====== Standard Library Imports ======
import io
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import CommandRunner, ImagePublisher, Narrator, Repository


@pytest.fixture
def publisher(tmp_path: Path) -> ImagePublisher:
    for name, version in (("common", "0.3.0"), ("imap-mail", "1.2.0")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "{version}"\n', encoding="utf-8"
        )
    narrator = Narrator("test", io.StringIO())
    return ImagePublisher(Repository(tmp_path), CommandRunner(narrator), narrator, "ghcr.io/ns")


def test_a_matching_tag(publisher: ImagePublisher):
    assert publisher.parse("imap-mail/v1.2.0") == ("imap-mail", "1.2.0")


@pytest.mark.parametrize(
    "tag", ["imap-mail/v1.3.0", "common/v0.3.0", "other/v1.0.0", "imap-mail/1.2.0", "v1.2.0", "x"]
)
def test_refused_tags(publisher: ImagePublisher, tag):
    with pytest.raises(ValueError):
        publisher.parse(tag)
