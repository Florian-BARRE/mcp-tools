# ====== Code Summary ======
# Behaviour of TaskId: only 1 to 64 ASCII letters, digits, '_' or '-' are accepted (fail-closed
# table).

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, TaskId


@pytest.mark.parametrize("raw", ["task_8edcda07287b", "a", "A-b_9", "x" * 64])
def test_accepts_well_formed_ids(raw):
    assert TaskId.parse(raw).value == raw


@pytest.mark.parametrize(
    "raw", ["", "x" * 65, "..", ".", "a/b", "a b", "../etc", "é", "a\0", ".hidden", None, 12, ["a"]]
)
def test_refuses_anything_else(raw):
    with pytest.raises(Refusal) as caught:
        TaskId.parse(raw)
    assert caught.value.category is CommonCategory.BAD_TASK
    assert TaskId.is_valid(raw) is False
