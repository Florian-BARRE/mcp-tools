# ====== Code Summary ======
# Behaviour of ChangeDetector: a change checks the projects it touches, all of them when it touches
# a shared path, none when it touches only repository documents.

# ====== Third-Party Library Imports ======
import pytest
from repo_tools import ChangeDetector

PROJECTS = ["common", "dropbox", "imap-mail"]


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        (["dropbox/src/x.py"], ["dropbox"]),
        (["imap-mail/README.md", "dropbox/uv.lock"], ["dropbox", "imap-mail"]),
        (["common/src/a.py"], PROJECTS),
        (["scripts/check_project.py"], PROJECTS),
        ([".github/workflows/ci.yaml"], PROJECTS),
        (["docs/README.md", "AGENTS.md"], []),
        (["unknown-folder/x"], []),
        ([], []),
    ],
)
def test_projects_to_check(changed, expected):
    assert ChangeDetector(PROJECTS).projects_to_check(changed) == expected
