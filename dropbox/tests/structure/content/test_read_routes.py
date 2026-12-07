# ====== Code Summary ======
# Structure guard: the sources call only the read routes of the Dropbox client, never a route that
# writes, moves, shares or deletes. Targets a route added by mistake, not a call hidden from the
# scan.

# ====== Standard Library Imports ======
import re
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[3] / "src" / "dropbox_server"
READ_ROUTES = {
    "users_get_current_account",
    "files_search_v2",
    "files_list_folder",
    "files_list_folder_continue",
    "files_get_metadata",
    "files_download",
}


def test_sources_call_only_read_routes():
    called: set[str] = set()
    for source in SOURCES.rglob("*.py"):
        called |= set(re.findall(r"_client\.(\w+)", source.read_text(encoding="utf-8")))
    assert called and called <= READ_ROUTES, f"not a read route: {sorted(called - READ_ROUTES)}"
