# ====== Code Summary ======
# Behaviour of NoteStore: notes are written under notes/ of the task's drop folder and read from the
# task's outbox; empty, misnamed or non-text notes are refused with the note categories.

# ====== Standard Library Imports ======
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, TaskDropArea, TaskOutbox
from server_template.libs.notes import NoteCategory, NoteStore

TASK = "task_9"


@pytest.fixture
def store(tmp_path: Path) -> NoteStore:
    (tmp_path / "drop").mkdir()
    (tmp_path / "outbox" / TASK).mkdir(parents=True)
    outbox = TaskOutbox(tmp_path / "outbox", max_file_bytes=100, max_total_bytes=100, max_files=2)
    return NoteStore(TaskDropArea(tmp_path / "drop", max_file_bytes=100), outbox)


def _refused(category, call):
    with pytest.raises(Refusal) as caught:
        call()
    assert caught.value.category is category


def test_write_lands_in_the_task_notes(store: NoteStore, tmp_path: Path):
    written = store.write(TASK, "today.txt", "héllo")
    assert written.local_path == tmp_path / "drop" / TASK / "notes" / "today.txt"
    assert written.local_path.read_text(encoding="utf-8") == "héllo"
    _refused(CommonCategory.ALREADY_EXISTS, lambda: store.write(TASK, "today.txt", "again"))


def test_write_refusals(store: NoteStore):
    _refused(NoteCategory.EMPTY_NOTE, lambda: store.write(TASK, "a.txt", "  "))
    _refused(NoteCategory.NOT_A_NOTE, lambda: store.write(TASK, "a.pdf", "x"))
    _refused(CommonCategory.BAD_TASK, lambda: store.write("../t", "a.txt", "x"))
    _refused(CommonCategory.BAD_PATH, lambda: store.write(TASK, "../a.txt", "x"))


def test_read_from_the_outbox(store: NoteStore, tmp_path: Path):
    (tmp_path / "outbox" / TASK / "in.txt").write_text("from client", encoding="utf-8")
    (tmp_path / "outbox" / TASK / "bin.txt").write_bytes(b"\xff\xfe")
    assert store.read(TASK, "in.txt") == "from client"
    _refused(NoteCategory.NOT_A_NOTE, lambda: store.read(TASK, "bin.txt"))
    _refused(NoteCategory.NOT_A_NOTE, lambda: store.read(TASK, "in.md"))
    _refused(CommonCategory.NOT_FOUND, lambda: store.read(TASK, "none.txt"))
