# ====== Code Summary ======
# DropboxCategory: the refusal reasons of the Dropbox side, added to the shared ones
# (CommonCategory: task folder, local file, limits, internal error). The values are those the
# clients already match on; a label never carries a path, a remote text or a secret.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class DropboxCategory(RefusalCategory):
    """Why a Dropbox call was refused, as the client sees it."""

    OUTSIDE_ALLOWED_ROOTS = (
        "outside_allowed_roots",
        "this path is outside the Dropbox folders this server may read",
    )
    BAD_PATH = ("bad_path", "a Dropbox path starts with '/' and has no empty, '.' or '..' part")
    NOT_FOUND = ("not_found", "nothing at this Dropbox path")
    NOT_A_FILE = ("not_a_file", "this Dropbox path is not a file")
    NOT_A_FOLDER = ("not_a_folder", "this Dropbox path is not a folder")
    BAD_QUERY = ("bad_query", "a search query is 1 to 1000 characters, not only spaces")
    DROPBOX_REFUSED = ("dropbox_refused", "Dropbox refused the request")
    DROPBOX_AUTH_REFUSED = (
        "dropbox_auth_refused",
        "Dropbox refused this server's authorization (the operator must renew it)",
    )
    RATE_LIMITED = ("rate_limited", "Dropbox asks to slow down: try again in a minute")
    DROPBOX_UNAVAILABLE = ("dropbox_unavailable", "Dropbox did not answer in time: try again later")
    BAD_CURSOR = (
        "bad_cursor",
        "this cursor was not given by this server, or the server restarted: list the folder again",
    )
    CHANGED_DURING_DOWNLOAD = (
        "changed_during_download",
        "the file changed on Dropbox or the transfer was cut: download it again",
    )
