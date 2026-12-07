# ====== Code Summary ======
# Behaviour of ToolBoundary: a Refusal reaches the client as its public sentence; any other
# exception as internal_error with a reference, its text kept out of the answer and out of the log.

# ====== Third-Party Library Imports ======
import pytest
from mcp.server.mcpserver.exceptions import ToolError
from mcp_server_base import CommonCategory, Refusal, ToolBoundary
from support.fakes import LogCapture

SENSITIVE = "token=sk-live-123 at /srv/secret/path http://10.0.0.5/internal"


def _tool_ok(task: str, count: int = 1) -> dict:
    """Return what it was given."""
    return {"task": task, "count": count}


def test_success_passes_through_with_the_same_signature():
    wrapped = ToolBoundary().wrap(_tool_ok)
    assert wrapped("t1", count=2) == {"task": "t1", "count": 2}
    assert wrapped.__name__ == "_tool_ok"
    assert wrapped.__doc__ == "Return what it was given."


def test_refusal_becomes_its_public_text():
    def refuse():
        raise Refusal(CommonCategory.BAD_TASK)

    with pytest.raises(ToolError) as caught:
        ToolBoundary().wrap(refuse)()
    assert str(caught.value) == Refusal(CommonCategory.BAD_TASK).public_text()


def test_unexpected_error_never_shows_its_text():
    def explode():
        raise RuntimeError(SENSITIVE)

    with LogCapture() as logs, pytest.raises(ToolError) as caught:
        ToolBoundary().wrap(explode)()
    answer = str(caught.value)
    assert answer.startswith("internal_error: ")
    assert "(ref " in answer
    assert SENSITIVE not in answer and "sk-live" not in logs.text and "/srv/secret" not in logs.text
    assert "unexpected=RuntimeError" in logs.text
    assert caught.value.__cause__ is None


def test_each_call_is_narrated_with_a_run_id():
    with LogCapture() as logs:
        ToolBoundary().wrap(_tool_ok)("t1")
    assert "START tool (name=_tool_ok, run_id=" in logs.text
    assert "outcome=ok" in logs.text
