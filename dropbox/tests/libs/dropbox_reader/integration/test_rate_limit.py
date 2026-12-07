# ====== Code Summary ======
# The real Dropbox SDK as DropboxClientFactory builds it, over the fake Dropbox at the HTTP level:
# a 429 asking to wait a day is answered rate_limited at once, the SDK never sleeping on it.

# ====== Standard Library Imports ======
import time

# ====== Third-Party Library Imports ======
import pytest
from dropbox_server.libs.cursor_seal import CursorSeal
from dropbox_server.libs.dropbox_reader import DropboxClientFactory, DropboxReader
from dropbox_server.libs.public_models import DropboxCategory
from dropbox_server.libs.root_policy import AllowedRoots
from mcp_server_base import Refusal
from support.fakes import FakeDropboxHttp

DAY = 86_400


def test_a_long_retry_after_is_refused_without_waiting(monkeypatch: pytest.MonkeyPatch):
    waits: list[float] = []
    monkeypatch.setattr(time, "sleep", waits.append)
    http = FakeDropboxHttp()
    http.retry_after = DAY
    client = DropboxClientFactory("key", "secret", "refresh", 5, "test/0").build(http.session())
    reader = DropboxReader(client, AllowedRoots(()), CursorSeal())
    with pytest.raises(Refusal) as caught:
        reader.metadata("/Clients")
    assert caught.value.category is DropboxCategory.RATE_LIMITED
    assert DAY not in waits and sum(waits) < 10
    assert sum(1 for r in http.requests if "/2/" in (r.url or "")) == 1
