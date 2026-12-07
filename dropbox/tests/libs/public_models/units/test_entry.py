# ====== Code Summary ======
# Behaviour of Entry: the SDK's file and folder metadata become entries with only the fields an
# client needs; anything the server cannot use gives no entry.

# ====== Third-Party Library Imports ======
from dropbox import files
from dropbox_server.libs.public_models import Entry, EntryKind
from support.fakes import FakeAccount


def test_a_file_and_a_folder():
    account = FakeAccount()
    file = Entry.from_metadata(FakeAccount.decode(account.wire("/Clients/ACME/quote.pdf")))
    assert file is not None and file.kind is EntryKind.FILE and file.size == 15
    assert set(file.describe()) == {
        "kind", "name", "path", "id", "rev", "size", "modified", "content_hash",
    }  # fmt: skip
    folder = Entry.from_metadata(FakeAccount.decode(account.wire("/Clients")))
    assert folder is not None and folder.describe() == {
        "kind": "folder", "name": "Clients", "path": "/Clients", "id": folder.id,
    }  # fmt: skip


def test_unusable_metadata_gives_no_entry():
    deleted = files.DeletedMetadata(name="x", path_lower="/x", path_display="/X")
    no_path = FakeAccount.decode(FakeAccount().wire("/Clients"))
    no_path.path_lower = None
    assert Entry.from_metadata(deleted) is None
    assert Entry.from_metadata(no_path) is None
    assert Entry.from_metadata(object()) is None
