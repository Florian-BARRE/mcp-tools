# ====== Code Summary ======
# Behaviour of DropboxReader against a fake SDK client: the roots resolved through Dropbox and every
# decision made on canonical paths (search, listing, sealed cursors, metadata, download), the exact
# revision downloaded and the connection always closed.

# ====== Third-Party Library Imports ======
import pytest
from dropbox import files
from dropbox_server.libs.cursor_seal import CursorSeal
from dropbox_server.libs.dropbox_reader import DropboxReader
from dropbox_server.libs.public_models import DropboxCategory
from dropbox_server.libs.root_policy import AllowedRoots
from mcp_server_base import Refusal
from support.fakes import FakeAccount, FakeDropboxClient

QUOTE = "/Clients/ACME/quote.pdf"


@pytest.fixture
def fake() -> FakeDropboxClient:
    return FakeDropboxClient()


def reader(fake, roots=(), seal=None) -> DropboxReader:
    return DropboxReader(fake, AllowedRoots(tuple(roots)), seal or CursorSeal(b"k" * 32))


def refused(call):
    with pytest.raises(Refusal) as caught:
        call()
    return caught.value.category


def test_roots_are_resolved_through_dropbox_whatever_their_case(fake):
    sut = reader(fake, ["/clients/acme"])
    assert sut.metadata(QUOTE).path_lower == QUOTE.lower()
    fake.account.files["/Clients/other.pdf"] = b"x"
    assert (
        refused(lambda: sut.metadata("/Clients/other.pdf")) is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    )
    assert fake.calls.count("files_get_metadata") == 3  # the root once, then each path


def test_a_root_that_is_not_a_folder_stops_everything(fake):
    sut = reader(fake, [QUOTE])
    assert refused(lambda: sut.metadata("/Clients")) is DropboxCategory.NOT_A_FOLDER


def test_unicode_paths_are_decided_on_what_dropbox_returns(fake):
    fake.account.folders.append("/Clients/Été")
    fake.account.files["/Clients/Été/a.pdf"] = b"%PDF"
    entry = reader(fake, ["/Clients"]).metadata("/clients/été/a.pdf")
    assert entry.path_lower == "/clients/été/a.pdf"


@pytest.mark.parametrize("path", ["id:abc", "rev:0123456789", "ns:1/x", "/A/../B", "relative"])
def test_id_rev_and_odd_paths_are_refused_before_any_call(fake, path: str):
    assert refused(lambda: reader(fake).metadata(path)) is DropboxCategory.BAD_PATH
    assert fake.calls == []


def test_the_top_has_no_metadata(fake):
    assert refused(lambda: reader(fake).metadata("/")) is DropboxCategory.BAD_PATH


def test_search_never_shows_outside_and_drops_entries_without_canonical_path(fake):
    original = fake.files_search_v2

    def with_odd_matches(query, options=None):
        result = original(query, options)
        odd = FakeAccount.decode(FakeAccount.file_wire("/Clients/ACME/odd.pdf", b"x"))
        odd.path_lower = None
        stray = FakeAccount.decode(fake.account.wire("/Private/photo.jpg"))
        for item in (odd, stray):
            result.matches.append(files.SearchMatchV2(metadata=files.MetadataV2.metadata(item)))
        return result

    fake.files_search_v2 = with_odd_matches
    found = reader(fake, ["/Clients/ACME"]).search("o", "", 50)
    assert found and all(entry.path_lower.startswith("/clients/acme") for entry in found)
    assert "odd.pdf" not in {entry.name for entry in found}


def test_search_from_the_top_searches_each_root(fake):
    found = reader(fake, ["/Clients", "/Private"]).search("p", "/", 50)
    assert {entry.name for entry in found} >= {"quote.pdf", "photo.jpg"}
    assert fake.calls.count("files_search_v2") == 2


def test_search_in_a_folder_outside_or_a_file_is_refused(fake):
    sut = reader(fake, ["/Clients"])
    assert (
        refused(lambda: sut.search("photo", "/Private", 50))
        is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    )
    assert refused(lambda: sut.search("x", QUOTE, 50)) is DropboxCategory.NOT_A_FOLDER
    assert "files_search_v2" not in fake.calls


@pytest.mark.parametrize("query", ["", "   ", "x" * 1001])
def test_a_query_dropbox_would_refuse_is_refused_before_any_call(fake, query: str):
    assert refused(lambda: reader(fake).search(query, "", 10)) is DropboxCategory.BAD_QUERY
    assert fake.calls == []


def test_search_is_bounded(fake):
    assert len(reader(fake).search("/", "", 2)) == 2


def test_top_listing_with_roots_shows_the_roots(fake):
    entries, cursor = reader(fake, ["/Clients"]).list_folder("/", 100, None)
    assert [entry.path for entry in entries] == ["/Clients"] and cursor is None


def test_listing_pages_through_a_sealed_cursor_that_stays_inside(fake):
    sut = reader(fake, ["/Clients"])
    first, cursor = sut.list_folder("/Clients/ACME", 1, None)
    assert len(first) == 1 and cursor and cursor.startswith("c1.")
    rest, last = sut.list_folder("", 100, cursor)
    assert rest and all(entry.path_lower.startswith("/clients/acme") for entry in rest)
    assert last is None


def test_raw_foreign_or_outside_cursors_are_refused(fake):
    seal = CursorSeal(b"k" * 32)
    sut = reader(fake, ["/Clients"], seal)
    assert refused(lambda: sut.list_folder("", 10, "raw")) is DropboxCategory.BAD_CURSOR
    foreign = CursorSeal().seal("/clients", "c")
    assert refused(lambda: sut.list_folder("", 10, foreign)) is DropboxCategory.BAD_CURSOR
    outside = seal.seal("/private", "c")
    assert (
        refused(lambda: sut.list_folder("", 10, outside)) is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    )
    top = seal.seal("", "c")
    assert refused(lambda: sut.list_folder("", 10, top)) is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    assert "files_list_folder_continue" not in fake.calls


def test_listing_outside_or_a_file_is_refused(fake):
    sut = reader(fake, ["/Clients"])
    assert (
        refused(lambda: sut.list_folder("/Private", 10, None))
        is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    )
    assert refused(lambda: sut.list_folder(QUOTE, 10, None)) is DropboxCategory.NOT_A_FOLDER
    assert "files_list_folder" not in fake.calls


def test_metadata_of_a_missing_path_is_not_found(fake):
    assert refused(lambda: reader(fake).metadata("/Nope.pdf")) is DropboxCategory.NOT_FOUND


def test_download_asks_the_checked_revision_and_closes_the_connection(fake):
    sut = reader(fake)
    source = sut.metadata(QUOTE)
    with sut.download(source) as (entry, chunks):
        assert b"".join(chunks) == b"%PDF quote ACME" and entry.rev == source.rev
    assert fake.responses[0].closed


def test_a_download_answer_of_another_revision_is_refused(fake):
    sut = reader(fake)
    source = sut.metadata(QUOTE)
    fake.download_metadata = FakeAccount.decode(FakeAccount.file_wire(QUOTE, b"changed since"))
    with pytest.raises(Refusal) as caught, sut.download(source):
        pass
    assert caught.value.category is DropboxCategory.CHANGED_DURING_DOWNLOAD
    assert fake.responses[0].closed


def test_a_download_answer_outside_the_roots_is_refused(fake):
    sut = reader(fake, ["/Clients"])
    source = sut.metadata(QUOTE)
    moved = FakeAccount.file_wire("/Private/quote.pdf", b"%PDF quote ACME")
    moved.update(id=source.id, rev=source.rev)
    fake.download_metadata = FakeAccount.decode(moved)
    with pytest.raises(Refusal) as caught, sut.download(source):
        pass
    assert caught.value.category is DropboxCategory.OUTSIDE_ALLOWED_ROOTS
    assert fake.responses[0].closed


def test_download_of_a_folder_is_refused(fake):
    sut = reader(fake)
    with pytest.raises(Refusal) as caught, sut.download(sut.metadata("/Clients")):
        pass
    assert caught.value.category is DropboxCategory.NOT_A_FILE
    assert "files_download" not in fake.calls
