# ====== Code Summary ======
# DropboxReader: the only unit that talks to Dropbox, through the official SDK, and only through
# read routes (search, list_folder, list_folder/continue, get_metadata, download,
# get_current_account). Every access decision uses the canonical paths Dropbox returns
# (AllowedRoots); listing cursors are sealed to their folder (CursorSeal); a download asks the exact
# revision checked beforehand and refuses an answer that differs. Every failure is a Refusal
# (DropboxCall).

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Final

# ====== Third-Party Library Imports ======
import requests
from dropbox import Dropbox, files
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..cursor_seal import CursorSeal
from ..public_models import DropboxCategory, Entry, EntryKind
from ..root_policy import ROOT, AllowedRoots, PathSyntax
from .dropbox_call import DropboxCall

# ====== Constants ======
DOWNLOAD_CHUNK: Final[int] = 1024 * 1024
# Dropbox's own bound of a search query (search_v2).
MAX_QUERY_LENGTH: Final[int] = 1000


class DropboxReader(LoggerClass):
    """Read-only access to one Dropbox account.

    Args:
        client (Dropbox): The SDK client (DropboxClientFactory).
        roots (AllowedRoots): The folders it may read.
        seal (CursorSeal): Binds listing cursors to their folder.
        call (DropboxCall | None): Runs each request behind public categories.
    """

    _client: Dropbox
    _roots: AllowedRoots
    _seal: CursorSeal
    _call: DropboxCall

    def __init__(
        self,
        client: Dropbox,
        roots: AllowedRoots,
        seal: CursorSeal,
        call: DropboxCall | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._client = client
        self._roots = roots
        self._seal = seal
        self._call = call or DropboxCall()

    # =======================
    #   Private Methods
    # =======================
    def _entry_at(self, path_lower: str) -> Entry | None:
        """The entry Dropbox returns for a normal path (None when it cannot be used)."""
        return Entry.from_metadata(
            self._call.run("get_metadata", lambda: self._client.files_get_metadata(path_lower))
        )

    def _lookup(self, path: str) -> Entry | None:
        """The checked entry at `path`; None for the account's top ('' or '/')."""
        normal = PathSyntax.normalize(path)
        if normal == ROOT:
            return None
        entry = self._entry_at(normal)
        if entry is None:
            raise Refusal(DropboxCategory.NOT_FOUND)
        if not self._roots.contains(entry.path_lower):
            raise Refusal(DropboxCategory.OUTSIDE_ALLOWED_ROOTS)
        return entry

    def _root_entry(self, root_lower: str) -> Entry:
        """The entry of one canonical root (the top listing when roots are declared)."""
        entry = self._entry_at(root_lower)
        if entry is None or not self._roots.contains(entry.path_lower):
            raise Refusal(DropboxCategory.NOT_FOUND)
        return entry

    def _visible(self, metadata: list[Any]) -> list[Entry]:
        """The entries of `metadata` whose canonical path lies inside the roots (others dropped)."""
        entries = [Entry.from_metadata(item) for item in metadata]
        return [e for e in entries if e is not None and self._roots.contains(e.path_lower)]

    def _chunks(self, response: requests.Response) -> Iterator[bytes]:
        """The body of a download; a cut transfer is a Refusal."""
        try:
            yield from response.iter_content(DOWNLOAD_CHUNK)
        except requests.RequestException as err:
            self.logger.warning(f"dropbox download: interrupted ({type(err).__name__})")
            raise Refusal(DropboxCategory.CHANGED_DURING_DOWNLOAD) from None

    # =======================
    #   Public Methods
    # =======================
    def check_authorization(self) -> None:
        """Prove the authorization works (startup check); nothing the account returns is kept."""
        self._call.run("get_current_account", self._client.users_get_current_account)

    def resolve_roots(self) -> None:
        """Ask Dropbox the canonical path of every declared root, once (until then nothing is
        allowed).

        Raises:
            Refusal: NOT_A_FOLDER for a root that is not a folder; BAD_PATH for an answer that is
                not canonical; a Dropbox failure.
        """
        if self._roots.resolved:
            return
        lowers: list[str] = []
        for root in self._roots.declared:
            entry = self._entry_at(root)
            if entry is None or entry.kind is not EntryKind.FOLDER:
                raise Refusal(DropboxCategory.NOT_A_FOLDER)
            lowers.append(entry.path_lower)
        self._roots.set_canonical(lowers)
        self.logger.info(f"allowed roots resolved (count={len(lowers)})")

    def search(self, query: str, path: str, max_results: int) -> list[Entry]:
        """Files and folders whose name or content matches `query`, under `path` (every root when
        '' or '/'), at most `max_results`.

        Raises:
            Refusal: BAD_QUERY, BAD_PATH, NOT_A_FOLDER, OUTSIDE_ALLOWED_ROOTS, a Dropbox failure.
        """
        if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_LENGTH:
            raise Refusal(DropboxCategory.BAD_QUERY)
        self.resolve_roots()
        folder = self._lookup(path)
        if folder is None:
            scopes = self._roots.canonical or (ROOT,)
        elif folder.kind is EntryKind.FOLDER:
            scopes = (folder.path_lower,)
        else:
            raise Refusal(DropboxCategory.NOT_A_FOLDER)
        found: list[Entry] = []
        for scope in scopes:
            options = files.SearchOptions(
                path=scope or None, max_results=max_results, file_status=files.FileStatus.active
            )
            result = self._call.run(
                "search", lambda o=options: self._client.files_search_v2(query, options=o)
            )
            found.extend(self._visible([match.metadata.get_metadata() for match in result.matches]))
            if len(found) >= max_results:
                break
        return found[:max_results]

    def list_folder(
        self, path: str, limit: int, cursor: str | None
    ) -> tuple[list[Entry], str | None]:
        """One page of a folder's entries and the sealed cursor of the next page (None: the last).

        A cursor continues the listing it was sealed for; `path` is then ignored.
        """
        self.resolve_roots()
        if cursor:
            folder_lower, raw = self._seal.open(cursor)
            if not self._roots.folder_allowed(folder_lower):
                raise Refusal(DropboxCategory.OUTSIDE_ALLOWED_ROOTS)
            result = self._call.run(
                "list_folder", lambda: self._client.files_list_folder_continue(raw)
            )
        else:
            folder = self._lookup(path)
            if folder is None and self._roots.canonical:
                return [self._root_entry(root) for root in self._roots.canonical], None
            if folder is not None and folder.kind is not EntryKind.FOLDER:
                raise Refusal(DropboxCategory.NOT_A_FOLDER)
            folder_lower = folder.path_lower if folder else ROOT
            result = self._call.run(
                "list_folder", lambda: self._client.files_list_folder(folder_lower, limit=limit)
            )
        next_cursor = self._seal.seal(folder_lower, result.cursor) if result.has_more else None
        return self._visible(result.entries), next_cursor

    def metadata(self, path: str) -> Entry:
        """One file or folder, inside the roots.

        Raises:
            Refusal: BAD_PATH for the top ('' or '/'), NOT_FOUND, OUTSIDE_ALLOWED_ROOTS, a
                Dropbox failure.
        """
        self.resolve_roots()
        entry = self._lookup(path)
        if entry is None:
            raise Refusal(DropboxCategory.BAD_PATH)
        return entry

    @contextmanager
    def download(self, source: Entry) -> Iterator[tuple[Entry, Iterator[bytes]]]:
        """The content of exactly the revision `source` names, with the metadata sent along.

        The connection is closed when the block ends, whatever happened.

        Raises:
            Refusal: NOT_A_FILE; CHANGED_DURING_DOWNLOAD if the answer is not that file and
                revision; OUTSIDE_ALLOWED_ROOTS; a Dropbox failure.
        """
        if source.kind is not EntryKind.FILE or not source.rev:
            raise Refusal(DropboxCategory.NOT_A_FILE)
        metadata, response = self._call.run(
            "download", lambda: self._client.files_download(f"rev:{source.rev}")
        )
        try:
            fresh = Entry.from_metadata(metadata)
            if fresh is None or (fresh.id, fresh.rev) != (source.id, source.rev):
                self.logger.warning("dropbox download: the answer is not the revision asked")
                raise Refusal(DropboxCategory.CHANGED_DURING_DOWNLOAD)
            if not self._roots.contains(fresh.path_lower):
                raise Refusal(DropboxCategory.OUTSIDE_ALLOWED_ROOTS)
            yield fresh, self._chunks(response)
        finally:
            response.close()
