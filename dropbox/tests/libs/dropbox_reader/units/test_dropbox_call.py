# ====== Code Summary ======
# Behaviour of DropboxCall: every failure of the SDK, the network or the answer becomes a public
# category, with no remote text in the refusal, its cause or the log.

# ====== Third-Party Library Imports ======
import pytest
import requests
from dropbox import exceptions, files
from dropbox_server.libs.dropbox_reader import DropboxCall
from dropbox_server.libs.public_models import DropboxCategory
from mcp_server_base import Refusal
from support.fakes import LogCapture

SENTINEL = "SENTINEL-7f3a-secret"


def _route_error(lookup) -> exceptions.ApiError:
    return exceptions.ApiError("req1", files.GetMetadataError.path(lookup), SENTINEL, "fr")


@pytest.mark.parametrize(
    ("failure", "category"),
    [
        (lambda: exceptions.AuthError("r1", SENTINEL), DropboxCategory.DROPBOX_AUTH_REFUSED),
        (lambda: exceptions.RateLimitError("r1", SENTINEL, 30), DropboxCategory.RATE_LIMITED),
        (
            lambda: requests.Timeout(f"https://api.dropboxapi.com {SENTINEL}"),
            DropboxCategory.DROPBOX_UNAVAILABLE,
        ),
        (
            lambda: exceptions.InternalServerError("r1", 503, SENTINEL),
            DropboxCategory.DROPBOX_UNAVAILABLE,
        ),
        (
            lambda: exceptions.BadInputError(
                "r1", f'{{"error": "invalid_grant", "d": "{SENTINEL}"}}'
            ),
            DropboxCategory.DROPBOX_AUTH_REFUSED,
        ),
        (lambda: exceptions.BadInputError("r1", SENTINEL), DropboxCategory.DROPBOX_REFUSED),
        (lambda: _route_error(files.LookupError.other), DropboxCategory.DROPBOX_REFUSED),
        (lambda: _route_error(files.LookupError.not_found), DropboxCategory.NOT_FOUND),
        (lambda: _route_error(files.LookupError.not_folder), DropboxCategory.NOT_A_FOLDER),
        (lambda: _route_error(files.LookupError.not_file), DropboxCategory.NOT_A_FILE),
        (lambda: ValueError(SENTINEL), DropboxCategory.DROPBOX_UNAVAILABLE),
        (lambda: KeyError(SENTINEL), DropboxCategory.DROPBOX_UNAVAILABLE),
        (lambda: TypeError(SENTINEL), DropboxCategory.DROPBOX_UNAVAILABLE),
    ],
)
def test_failures_become_public_categories_with_nothing_remote_logged(failure, category):
    def request():
        raise failure()

    with LogCapture() as log, pytest.raises(Refusal) as caught:
        DropboxCall().run("get_metadata", request)
    assert caught.value.category is category
    assert caught.value.__cause__ is None and caught.value.__suppress_context__
    assert SENTINEL not in caught.value.public_text()
    assert log.lines and not log.contains(SENTINEL) and not log.contains("dropboxapi")


@pytest.mark.parametrize("request_id", [f"id {SENTINEL}", "SENTINEL7f3aRemoteId0123"])
def test_no_request_id_of_dropbox_is_logged(request_id: str):
    def request():
        raise exceptions.AuthError(request_id, "x")

    with LogCapture() as log, pytest.raises(Refusal):
        DropboxCall().run("get_metadata", request)
    assert log.lines and not log.contains("SENTINEL") and not log.contains("request")


def test_a_success_returns_the_answer():
    assert DropboxCall().run("get_metadata", lambda: 42) == 42
