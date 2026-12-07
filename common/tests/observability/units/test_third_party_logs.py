# ====== Code Summary ======
# ThirdPartyLogs keeps only the static part of a library's log record: the template without its
# arguments, a fixed text for a preformatted message, the error's type without its text.

# ====== Standard Library Imports ======
import logging
from collections.abc import Iterator

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base.observability import ThirdPartyLogs
from mcp_server_base.observability.third_party_logs import WITHHELD
from support.fakes import LogCapture

FAKE = "fake-value-zq81"


@pytest.fixture
def logs() -> Iterator[LogCapture]:
    root = logging.getLogger()
    saved = (root.handlers[:], root.level)
    ThirdPartyLogs.install("DEBUG")
    with LogCapture() as capture:
        yield capture
    root.handlers[:] = saved[0]
    root.setLevel(saved[1])


def test_records_keep_their_template_only(logs):
    library = logging.getLogger("mcp.server.transport_security")
    library.warning(f"Invalid Host header: {FAKE}")
    library.info("Processing request of type %s for %r", "CallToolRequest", FAKE)
    try:
        raise ValueError(f"Parse error: {FAKE}")
    except ValueError:
        logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
    assert FAKE not in logs.text
    assert WITHHELD in logs.lines[0]
    assert "Processing request of type %s for %r" in logs.lines[1]
    assert "(ValueError)" in logs.lines[2]


def test_an_unknown_level_is_kept_by_number(logs):
    logging.getLogger("x").log(15, "custom %s", FAKE)
    assert FAKE not in logs.text and "custom %s" in logs.text
