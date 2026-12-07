# ====== Code Summary ======
# Behaviour of AllowedRoots: decisions on Dropbox's canonical paths only and on whole components,
# missing or odd canonical paths refused, nothing allowed before the roots are resolved.

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.libs.public_models import DropboxCategory
from dropbox_server.libs.root_policy import AllowedRoots
from mcp_server_base import Refusal


def _resolved() -> AllowedRoots:
    roots = AllowedRoots(("/Clients",))
    roots.set_canonical(["/clients"])
    return roots


def test_no_root_or_the_top_allows_every_canonical_path():
    for declared in ((), ("/Clients", "/")):
        roots = AllowedRoots(declared)
        assert roots.resolved and roots.contains("/Private/photo.jpg")
        assert roots.folder_allowed("")


def test_nothing_is_allowed_before_the_roots_are_resolved():
    roots = AllowedRoots(("/Clients",))
    with pytest.raises(Refusal) as refused:
        roots.contains("/clients/x.pdf")
    assert refused.value.category is DropboxCategory.DROPBOX_UNAVAILABLE


def test_decisions_use_canonical_paths_on_whole_components():
    roots = _resolved()
    assert roots.contains("/clients/acme/x.pdf") and roots.contains("/clients")
    assert not roots.contains("/clients 2/x.pdf")
    assert not roots.contains("/Clients/x.pdf")  # a display form is not canonical
    assert not roots.contains("/private")
    assert not roots.folder_allowed("")  # the top is not listed when roots are declared


@pytest.mark.parametrize("odd", [None, "", "relative", "/clients/../private", "/clients/", 42])
def test_missing_or_odd_canonical_paths_are_refused(odd):
    assert not _resolved().contains(odd)


def test_canonical_roots_must_be_canonical_and_complete():
    for lowers in (["clients"], [], ["/clients", "/other"]):
        with pytest.raises(Refusal):
            AllowedRoots(("/Clients",)).set_canonical(lowers)


def test_a_declared_root_must_be_a_dropbox_path():
    with pytest.raises(Refusal):
        AllowedRoots(("Clients",))
