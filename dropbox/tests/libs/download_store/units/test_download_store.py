# ====== Code Summary ======
# Behaviour of DownloadStore over the shared task area: a download lands in its task's folder only,
# nothing is ever overwritten (also when the name is taken mid-download), the body is checked
# against its size and content hash, no temporary name is ever visible, and nothing is left after a
# failure.

# ====== Standard Library Imports ======
import os
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.libs.download_store import DownloadStore, SaveStatus
from dropbox_server.libs.public_models import DropboxCategory, Entry
from mcp_server_base import CommonCategory, Refusal, TaskDropArea
from support.fakes import FakeAccount

CONTENT = b"%PDF quote ACME"
TASK = "task_1"


def entry(content: bytes = CONTENT) -> Entry:
    found = Entry.from_metadata(
        FakeAccount.decode(FakeAccount.file_wire("/Clients/quote.pdf", content))
    )
    assert found is not None
    return found


@pytest.fixture
def drop(tmp_path: Path) -> Path:
    root = tmp_path / "drop"
    root.mkdir()
    return root


def store(drop: Path, limit: int = 1000) -> DownloadStore:
    return DownloadStore(TaskDropArea(drop, limit), limit)


def refused(call):
    with pytest.raises(Refusal) as caught:
        call()
    return caught.value.category


def tree(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def test_the_default_destination_is_the_file_name(drop: Path):
    assert store(drop).destination(TASK, "", entry()) == "quote.pdf"
    assert store(drop).destination(TASK, "ACME/d.pdf", entry()) == "ACME/d.pdf"


@pytest.mark.parametrize(
    "dest", ["/etc/passwd", "../x.pdf", "a/../../x", ".hidden", "a/.git/x", "a//b", "a/", "a\\b"]
)
def test_destinations_outside_or_hidden_are_refused(drop: Path, dest: str):
    assert refused(lambda: store(drop).destination(TASK, dest, entry())) is CommonCategory.BAD_PATH


@pytest.mark.parametrize("task", ["", "../t", "a/b", "t" * 65, ".x"])
def test_a_bad_task_is_refused(drop: Path, task: str):
    assert refused(lambda: store(drop).destination(task, "", entry())) is CommonCategory.BAD_TASK
    assert (
        refused(lambda: store(drop).save(task, "x.pdf", entry(), [CONTENT]))
        is CommonCategory.BAD_TASK
    )
    assert tree(drop) == []


def test_too_large_is_refused_before_download(drop: Path):
    assert (
        refused(lambda: store(drop, 4).destination(TASK, "", entry())) is CommonCategory.TOO_LARGE
    )


def test_save_writes_into_the_task_folder_only(drop: Path):
    saved = store(drop).save(TASK, "ACME/2026/quote.pdf", entry(), iter([CONTENT[:3], CONTENT[3:]]))
    assert saved.status is SaveStatus.SAVED
    assert saved.local.local_path == drop / TASK / "ACME/2026/quote.pdf"
    assert saved.local.local_path.read_bytes() == CONTENT
    assert tree(drop) == [TASK, f"{TASK}/ACME", f"{TASK}/ACME/2026", f"{TASK}/ACME/2026/quote.pdf"]
    described = saved.describe()
    assert described["status"] == "saved" and described["relative_path"] == "ACME/2026/quote.pdf"
    assert described["dropbox"]["content_hash"] == entry().content_hash


def test_two_tasks_never_share_a_file(drop: Path):
    store(drop).save("task_a", "quote.pdf", entry(), [CONTENT])
    other = entry(b"%PDF another one")
    saved = store(drop).save("task_b", "quote.pdf", other, [b"%PDF another one"])
    assert saved.status is SaveStatus.SAVED
    assert (drop / "task_a/quote.pdf").read_bytes() == CONTENT


def test_a_link_on_the_way_is_refused(drop: Path, tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (drop / TASK).mkdir()
    (drop / TASK / "escape").symlink_to(outside)
    category = refused(lambda: store(drop).save(TASK, "escape/x.pdf", entry(), [CONTENT]))
    assert category is CommonCategory.BAD_PATH and list(outside.iterdir()) == []


def test_no_temporary_name_is_ever_visible(drop: Path):
    seen: list[list[str]] = []

    def watching():
        yield CONTENT[:4]
        seen.append(os.listdir(drop / TASK))
        yield CONTENT[4:]

    store(drop).save(TASK, "quote.pdf", entry(), watching())
    assert seen == [[]]


def test_the_same_content_already_there_is_reported(drop: Path):
    (drop / TASK).mkdir()
    (drop / TASK / "quote.pdf").write_bytes(CONTENT)
    saved = store(drop).existing(TASK, "quote.pdf", entry())
    assert saved is not None and saved.status is SaveStatus.ALREADY_SAVED
    assert saved.local.local_path == drop / TASK / "quote.pdf"
    assert store(drop).existing(TASK, "other.pdf", entry()) is None
    assert store(drop).existing("new_task", "quote.pdf", entry()) is None


@pytest.mark.parametrize("other", [b"someone else's file", b"%PDF quote ACMF"])
def test_a_different_file_is_never_overwritten(drop: Path, other: bytes):
    (drop / TASK).mkdir()
    (drop / TASK / "quote.pdf").write_bytes(other)
    sut = store(drop)
    assert (
        refused(lambda: sut.existing(TASK, "quote.pdf", entry())) is CommonCategory.ALREADY_EXISTS
    )
    assert (
        refused(lambda: sut.save(TASK, "quote.pdf", entry(), [CONTENT]))
        is CommonCategory.ALREADY_EXISTS
    )
    assert (drop / TASK / "quote.pdf").read_bytes() == other
    assert tree(drop) == [TASK, f"{TASK}/quote.pdf"]


def test_a_link_folder_fifo_or_hard_link_at_the_name_is_never_followed(drop: Path):
    folder = drop / TASK
    folder.mkdir()
    (folder / "secret").write_bytes(CONTENT)
    (folder / "link.pdf").symlink_to(folder / "secret")
    (folder / "dir.pdf").mkdir()
    os.mkfifo(folder / "fifo.pdf")
    os.link(folder / "secret", folder / "hard.pdf")
    for name in ("link.pdf", "dir.pdf", "fifo.pdf", "hard.pdf"):
        assert (
            refused(lambda n=name: store(drop).existing(TASK, n, entry()))
            is CommonCategory.ALREADY_EXISTS
        )


def test_a_name_taken_during_the_download_is_not_overwritten(drop: Path):
    def racing(content: bytes):
        yield CONTENT[:4]
        (drop / TASK / "quote.pdf").write_bytes(content)
        yield CONTENT[4:]

    sut = store(drop)
    (drop / TASK).mkdir()
    category = refused(lambda: sut.save(TASK, "quote.pdf", entry(), racing(b"someone else")))
    assert category is CommonCategory.ALREADY_EXISTS
    assert (drop / TASK / "quote.pdf").read_bytes() == b"someone else"
    (drop / TASK / "quote.pdf").unlink()
    # The same file put there meanwhile is reported as such.
    assert sut.save(TASK, "quote.pdf", entry(), racing(CONTENT)).status is SaveStatus.ALREADY_SAVED


def test_a_cut_longer_or_changed_body_is_refused_and_leaves_nothing(drop: Path):
    sut = store(drop)
    for body in ([CONTENT[:5]], [CONTENT, b"more"], [b"X" * len(CONTENT)]):
        category = refused(lambda b=body: sut.save(TASK, "x.pdf", entry(), b))
        assert category is DropboxCategory.CHANGED_DURING_DOWNLOAD
    assert tree(drop) == [TASK]


def test_a_body_larger_than_the_limit_stops(drop: Path):
    big = entry(b"0" * 30)
    category = refused(lambda: store(drop, 20).save(TASK, "x.pdf", big, [b"0" * 15, b"0" * 15]))
    assert category is CommonCategory.TOO_LARGE
    assert tree(drop) == [TASK]


def test_an_interrupted_download_leaves_nothing(drop: Path):
    def broken():
        yield b"part"
        raise Refusal(DropboxCategory.CHANGED_DURING_DOWNLOAD)

    with pytest.raises(Refusal):
        store(drop).save(TASK, "x.pdf", entry(), broken())
    assert tree(drop) == [TASK]
