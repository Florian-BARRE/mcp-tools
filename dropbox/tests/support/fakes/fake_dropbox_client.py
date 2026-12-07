# ====== Code Summary ======
# FakeDropboxClient: the read routes of the SDK's `dropbox.Dropbox` over a FakeAccount, answering
# with the SDK's own objects. It records every route called, can be told to raise like the SDK
# does, and lets a test replace the download answer (other metadata, a cut body).

# ====== Standard Library Imports ======
from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

# ====== Third-Party Library Imports ======
from dropbox import exceptions, files

# ====== Local Project Imports ======
from .fake_account import FakeAccount


def not_found() -> exceptions.ApiError:
    """The ApiError Dropbox raises for a missing path."""
    return exceptions.ApiError(
        "req1", files.GetMetadataError.path(files.LookupError.not_found), None, None
    )


class FakeResponse:
    """A download body, given in chunks."""

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks
        self.closed = False

    def iter_content(self, _size: int) -> Iterator[bytes]:
        yield from self._chunks

    def close(self) -> None:
        self.closed = True


class FakeDropboxClient:
    """The read routes of `dropbox.Dropbox`.

    Attributes:
        account (FakeAccount): What the fake serves.
        calls (list[str]): The routes called, in order.
        failure (Callable[[], Exception] | None): Raised by every route when set.
        responses (list[FakeResponse]): The download bodies handed out.
        download_metadata (Any): Replaces the metadata a download answers with.
        download_body (list[bytes] | None): Replaces the body a download answers with.
    """

    def __init__(self, account: FakeAccount | None = None) -> None:
        self.account = account or FakeAccount()
        self.calls: list[str] = []
        self.failure: Callable[[], Exception] | None = None
        self.responses: list[FakeResponse] = []
        self.download_metadata: Any = None
        self.download_body: list[bytes] | None = None

    # =======================
    #   Private Methods
    # =======================
    def _route(self, name: str) -> None:
        self.calls.append(name)
        if self.failure is not None:
            raise self.failure()

    def _metadata(self, path: str) -> Any:
        wire = self.account.wire(path)
        if wire is None:
            raise not_found()
        return FakeAccount.decode(wire)

    # =======================
    #   Public Methods
    # =======================
    def users_get_current_account(self) -> Any:
        self._route("users_get_current_account")
        return object()

    def files_get_metadata(self, path: str) -> Any:
        self._route("files_get_metadata")
        return self._metadata(path)

    def files_list_folder(self, path: str, limit: int | None = None) -> Any:
        self._route("files_list_folder")
        self._metadata(path)
        entries = self.account.children(path.lower())
        page = entries[: limit or len(entries)]
        return files.ListFolderResult(
            entries=[FakeAccount.decode(wire) for wire in page],
            cursor=json.dumps([path.lower(), len(page)]),
            has_more=len(page) < len(entries),
        )

    def files_list_folder_continue(self, cursor: str) -> Any:
        self._route("files_list_folder_continue")
        folder_lower, start = json.loads(cursor)
        rest = self.account.children(folder_lower)[start:]
        return files.ListFolderResult(
            entries=[FakeAccount.decode(wire) for wire in rest], cursor="end", has_more=False
        )

    def files_search_v2(self, query: str, options: Any = None) -> Any:
        self._route("files_search_v2")
        scope = (options.path or "").lower() if options else ""
        limit = options.max_results if options else 100
        hits = self.account.search(query, scope, limit)
        matches = [
            files.SearchMatchV2(metadata=files.MetadataV2.metadata(FakeAccount.decode(hit)))
            for hit in hits
        ]
        return files.SearchV2Result(matches=matches, has_more=False)

    def files_download(self, path: str) -> Any:
        self._route("files_download")
        found = self.account.by_revision(path)
        if found is None:
            raise not_found()
        wire, content = found
        response = FakeResponse(self.download_body or [content[:4], content[4:]])
        self.responses.append(response)
        return self.download_metadata or FakeAccount.decode(wire), response
