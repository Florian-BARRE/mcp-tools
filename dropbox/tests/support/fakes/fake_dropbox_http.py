# ====== Code Summary ======
# FakeDropboxHttp: a fake Dropbox at the HTTP level, mounted as the transport of the SDK's
# requests session, so the real SDK runs end to end (token refresh, RPC routes, downloads) without
# any network. It answers the read routes from a FakeAccount, records every request, and can be
# told to replace the refresh answer or the lookup answer. Test code only: the tests use it and the
# smoke image adds it in its own Docker stage; the production image and the installed package
# never contain it.

# ====== Standard Library Imports ======
from __future__ import annotations

import io
import json
from typing import Any, Final
from urllib.parse import urlsplit

# ====== Third-Party Library Imports ======
import requests
from requests.adapters import BaseAdapter

# ====== Local Project Imports ======
from .fake_account import FakeAccount

# ====== Constants ======
API_HOST: Final[str] = "api.dropboxapi.com"
CONTENT_HOST: Final[str] = "content.dropboxapi.com"
ACCESS_TOKEN: Final[str] = "sl.fake-access-token"
REQUEST_ID: Final[str] = "fakereq01"
# A complete FullAccount, as the SDK decodes it (the startup check's first call).
ACCOUNT: Final[dict[str, Any]] = {
    "account_id": "dbid:AAH4f99T0taONIb-OurWxbNQ6ywGRopQngc",
    "name": {
        "given_name": "Test",
        "surname": "Account",
        "familiar_name": "Test",
        "display_name": "Test Account",
        "abbreviated_name": "TA",
    },
    "email": "test@example.com",
    "email_verified": True,
    "disabled": False,
    "locale": "en",
    "referral_link": "https://db.tt/test",
    "is_paired": False,
    "account_type": {".tag": "basic"},
    "root_info": {".tag": "user", "root_namespace_id": "3235641", "home_namespace_id": "3235641"},
}
_NOT_FOUND: Final[dict[str, Any]] = {
    "error_summary": "path/not_found/",
    "error": {".tag": "path", "path": {".tag": "not_found"}},
}


class FakeDropboxHttp(BaseAdapter):
    """The Dropbox endpoints the SDK calls, over a fake account.

    Attributes:
        account (FakeAccount): What the fake serves.
        requests (list[requests.PreparedRequest]): Every request received, in order.
        refresh_answer (tuple[int, bytes] | None): Replaces the token refresh answer.
        lookup_answer (Any): Replaces every get_metadata answer (any JSON value).
        retry_after (int | None): When set, every API call is answered 429 asking to wait that many
            seconds.
    """

    def __init__(self, account: FakeAccount | None = None) -> None:
        super().__init__()
        self.account = account or FakeAccount()
        self.requests: list[requests.PreparedRequest] = []
        self.refresh_answer: tuple[int, bytes] | None = None
        self.lookup_answer: Any = None
        self.retry_after: int | None = None

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _reply(request: Any, status: int, body: bytes, content_type: str) -> requests.Response:
        response = requests.Response()
        response.status_code = status
        response.request = request
        response.url = request.url
        response.raw = io.BytesIO(body)
        response.headers["Content-Type"] = content_type
        response.headers["X-Dropbox-Request-Id"] = REQUEST_ID
        return response

    def _json(self, request: Any, status: int, payload: Any) -> requests.Response:
        return self._reply(request, status, json.dumps(payload).encode(), "application/json")

    def _list(self, request: Any, folder_lower: str, start: int, limit: int) -> requests.Response:
        children = self.account.children(folder_lower)
        page = children[start : start + limit]
        cursor = json.dumps([folder_lower, start + limit, limit])
        more = start + limit < len(children)
        return self._json(request, 200, {"entries": page, "cursor": cursor, "has_more": more})

    def _search(self, request: Any, arg: dict[str, Any]) -> requests.Response:
        options = arg.get("options") or {}
        hits = self.account.search(
            str(arg.get("query", "")),
            (options.get("path") or "").lower(),
            int(options.get("max_results", 100)),
        )
        matches = [{"metadata": {".tag": "metadata", "metadata": hit}} for hit in hits]
        return self._json(request, 200, {"matches": matches, "has_more": False})

    def _download(self, request: Any) -> requests.Response:
        found = self.account.by_revision(json.loads(request.headers["Dropbox-API-Arg"])["path"])
        if found is None:
            return self._json(request, 409, _NOT_FOUND)
        wire, content = found
        response = self._reply(request, 200, content, "application/octet-stream")
        response.headers["Dropbox-API-Result"] = json.dumps(wire)
        return response

    def _rpc(self, request: Any, route: str) -> requests.Response:
        arg = json.loads(request.body or b"null")
        if route == "users/get_current_account":
            return self._json(request, 200, ACCOUNT)
        if route == "files/get_metadata":
            if self.lookup_answer is not None:
                return self._json(request, 200, self.lookup_answer)
            found = self.account.wire(arg["path"])
            return (
                self._json(request, 200, found) if found else self._json(request, 409, _NOT_FOUND)
            )
        if route == "files/list_folder":
            return self._list(request, arg["path"].lower(), 0, int(arg.get("limit") or 1000))
        if route == "files/list_folder/continue":
            folder_lower, start, limit = json.loads(arg["cursor"])
            return self._list(request, folder_lower, start, limit)
        if route == "files/search_v2":
            return self._search(request, arg)
        return self._json(request, 400, {"error": "route not served by the fake"})

    # =======================
    #   Public Methods
    # =======================
    def send(self, request: requests.PreparedRequest, **_: Any) -> requests.Response:
        """Answer one request of the SDK (never anything outside Dropbox's two hosts)."""
        self.requests.append(request)
        url = urlsplit(request.url or "")
        if url.scheme != "https" or url.hostname not in (API_HOST, CONTENT_HOST):
            raise requests.ConnectionError("the fake Dropbox serves Dropbox's hosts only")
        if url.path == "/oauth2/token":
            if self.refresh_answer is not None:
                status, body = self.refresh_answer
                return self._reply(request, status, body, "application/json")
            token = {"access_token": ACCESS_TOKEN, "expires_in": 14400, "token_type": "bearer"}
            return self._json(request, 200, token)
        if self.retry_after is not None:
            reason = {"reason": {".tag": "too_many_requests"}, "retry_after": self.retry_after}
            return self._json(
                request, 429, {"error_summary": "too_many_requests/", "error": reason}
            )
        if url.hostname == CONTENT_HOST and url.path == "/2/files/download":
            return self._download(request)
        return self._rpc(request, url.path.removeprefix("/2/"))

    def close(self) -> None:
        """Nothing to release."""

    def session(self) -> requests.Session:
        """A requests session whose every request comes here."""
        session = requests.Session()
        session.mount("https://", self)
        session.mount("http://", self)
        return session
