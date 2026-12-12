# ====== Code Summary ======
# ImapSession: one logged-in imap-tools MailBox seen through the MailboxSession contract. Every
# read selects its folder with EXAMINE (read-only: the server cannot change a flag) and fetches
# with BODY.PEEK through ImapFetch, bounded: a page without criteria is fetched by sequence
# numbers (no search over the folder), a search keeps at most MAX_SEARCH_RESULTS uids, rows read
# only their header fields as a partial fetch, a message's announced size is checked and its body
# read as a partial fetch in the same selection, LIST keeps at most MAX_FOLDERS folders. Moving
# is one `UID MOVE` (RFC 6851) when the server announces MOVE (Gmail, Dovecot); a server without it
# but with UIDPLUS (OVH) gets ImapCopyExpunge; one with neither is refused with nothing sent. Every
# uid must exist and none be a draft first. imap-tools' own move is never called. An unknown
# folder becomes FOLDER_NOT_FOUND; every other IMAP failure is left to ImapMailbox, which maps it.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from typing import Any, Final

# ====== Third-Party Library Imports ======
from imap_tools import MailMessageFlags
from imap_tools.errors import MailboxFolderSelectError, MailboxFolderStatusError, MailboxMoveError
from imap_tools.utils import check_command_status, encode_folder
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .folder_info import FolderInfo
from .folder_status import FolderStatus
from .imap_copy_expunge import ImapCopyExpunge
from .imap_copy_uid import ImapCopyUid
from .imap_criteria import ImapCriteria
from .imap_fetch import ImapFetch
from .imap_rows import ImapRows
from .mailbox_category import MailboxCategory
from .mailbox_session import MailboxSession
from .message_row import RowPage
from .message_summary import MessageSummary
from .page_request import PageRequest
from .raw_message import RawMessage

# ====== Constants ======
_APPENDUID: Final[re.Pattern[bytes]] = re.compile(rb"APPENDUID \d+ (\d+)")
_STATUS_ITEMS: Final[tuple[str, ...]] = ("MESSAGES", "UNSEEN", "UIDNEXT", "UIDVALIDITY")
_MOVE: Final[str] = "MOVE"
_UIDPLUS: Final[str] = "UIDPLUS"
_DRAFT: Final[str] = "\\draft"
# imap-tools gives this delimiter to a server without hierarchy (LIST answers NIL).
_NO_DELIMITER: Final[str] = "NIL"
# The most uids a search keeps, and the most folders LIST may give: beyond, the call is refused.
MAX_SEARCH_RESULTS: Final[int] = 10_000
MAX_FOLDERS: Final[int] = 1_000


class ImapSession(MailboxSession):
    """One open IMAP connection.

    Args:
        box (Any): A logged-in imap-tools MailBox (from VerifiedImapOpener).
        max_message_bytes (int): The largest message fetched whole.
    """

    _box: Any
    _max_message_bytes: int

    def __init__(self, box: Any, max_message_bytes: int) -> None:
        self._box = box
        self._max_message_bytes = max_message_bytes

    # =======================
    #   Private Methods
    # =======================
    @property
    def _fetch(self) -> ImapFetch:
        return ImapFetch(self._box.client)

    def _select(self, folder: str, readonly: bool = True) -> int:
        """Select `folder`, read-only (EXAMINE) unless a move needs it writable; its message
        count (EXISTS), 0 when the server does not say it."""
        try:
            result = self._box.folder.set(folder, readonly=readonly)
        except MailboxFolderSelectError:
            raise Refusal(MailboxCategory.FOLDER_NOT_FOUND) from None
        data = result[1] if isinstance(result, tuple) and len(result) > 1 else None
        first = data[0] if data else None
        return int(first) if isinstance(first, bytes) and first.isdigit() else 0

    def _search(self, criterion: str, charset: str) -> list[str]:
        """The matching uids of the selected folder, at most MAX_SEARCH_RESULTS."""
        uids = self._box.uids(criterion, charset)
        if len(uids) > MAX_SEARCH_RESULTS:
            raise Refusal(MailboxCategory.TOO_MANY_RESULTS)
        return uids

    def _numbered_page(self, exists: int, request: PageRequest) -> RowPage:
        """A page of the whole folder by sequence numbers: no search, only the page fetched."""
        if request.newest_first:
            high = exists - request.offset
            low = max(1, high - request.limit + 1)
        else:
            low = request.offset + 1
            high = min(exists, request.offset + request.limit)
        fetched = self._fetch.rows_by_number(low, high, request.extra_headers)
        return RowPage(total=exists, rows=self._rows(fetched, request))

    @staticmethod
    def _rows(fetched: list[Any], request: PageRequest) -> list[Any]:
        rows = [ImapRows.row(message, request.extra_headers) for message in fetched]
        rows.sort(key=lambda row: int(row.uid or 0), reverse=request.newest_first)
        return rows[: request.limit]

    # =======================
    #   Reading
    # =======================
    def folders(self) -> list[FolderInfo]:
        """Every folder of the mailbox, at most MAX_FOLDERS."""
        listed = self._box.folder.list()
        if len(listed) > MAX_FOLDERS:
            raise Refusal(MailboxCategory.TOO_MANY_FOLDERS)
        return [
            FolderInfo(
                name=info.name,
                flags=frozenset(flag.lower() for flag in info.flags),
                delim="" if info.delim in (None, _NO_DELIMITER) else info.delim,
            )
            for info in listed
        ]

    def status(self, folder: str) -> FolderStatus:
        """The counters of one folder (STATUS)."""
        try:
            found = self._box.folder.status(folder, _STATUS_ITEMS)
        except MailboxFolderStatusError:
            raise Refusal(MailboxCategory.FOLDER_NOT_FOUND) from None
        return FolderStatus(
            messages=found.get("MESSAGES", 0),
            unseen=found.get("UNSEEN", 0),
            uidnext=found.get("UIDNEXT", 0),
            uidvalidity=found.get("UIDVALIDITY", 0),
        )

    def page(self, folder: str, request: PageRequest) -> RowPage:
        """The whole folder by sequence numbers; with criteria, a bounded UID SEARCH sorted by
        uid (the protocol does not order it), then one FETCH of the page's rows."""
        exists = self._select(folder)
        if request.query.is_empty():
            return self._numbered_page(exists, request)
        criterion, charset = ImapCriteria.build(request.query)
        uids = sorted(self._search(criterion, charset), key=int, reverse=request.newest_first)
        chosen = uids[request.offset : request.offset + request.limit]
        fetched = self._fetch.rows_by_uid(chosen, request.extra_headers)
        return RowPage(total=len(uids), rows=self._rows(fetched, request))

    def fetch(self, folder: str, uid: str, max_bytes: int | None = None) -> RawMessage:
        """One message: its announced size checked, then its body read as a partial fetch, in
        the same selection."""
        limit = min(self._max_message_bytes, max_bytes or self._max_message_bytes)
        self._select(folder)
        size = self._fetch.size(uid)
        if size is None:
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        if size > limit:
            raise Refusal(MailboxCategory.MESSAGE_TOO_LARGE)
        found = self._fetch.body(uid, limit)
        if found is None:
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        message, raw = found
        if len(raw) > limit:
            raise Refusal(MailboxCategory.MESSAGE_TOO_LARGE)
        return RawMessage(
            uid=uid,
            folder=folder,
            raw=raw,
            subject=message.subject or "",
            sender=message.from_ or "",
            date=ImapRows.date(message),
            flags=frozenset(flag.lower() for flag in message.flags),
        )

    def flagged(self, folder: str, limit: int) -> list[MessageSummary]:
        """The flagged messages of one folder, newest first."""
        self._select(folder)
        uids = sorted(self._search("FLAGGED", "US-ASCII"), key=int, reverse=True)[:limit]
        fetched = self._fetch.rows_by_uid(uids)
        fetched.sort(key=lambda message: int(message.uid or 0), reverse=True)
        return [ImapRows.summary(message) for message in fetched]

    def thread_headers(self, folder: str, uid: str) -> tuple[str | None, list[str]]:
        """The threading headers of a reply to this message."""
        self._select(folder)
        message = self._fetch.thread(uid)
        if message is None:
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        return ImapRows.thread(message)

    # =======================
    #   Writing
    # =======================
    def _announced(self) -> set[str]:
        """What the server announces to this logged-in session. A server may list more only after
        the login, which the list imaplib keeps from the connection never shows."""
        _, data = self._box.client.capability()
        return {word for item in data if item for word in item.decode().upper().split()}

    def move(self, folder: str, uids: list[str], to_folder: str) -> dict[str, str] | None:
        """MOVE when announced, else COPY then UID EXPUNGE (UIDPLUS); the new uids from COPYUID."""
        announced = self._announced()
        if _MOVE not in announced and _UIDPLUS not in announced:
            raise Refusal(MailboxCategory.MOVE_UNSUPPORTED)
        self._select(folder, readonly=False)
        flags = self._fetch.flags(uids)
        if set(flags) != set(uids):
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        if any(_DRAFT in found for found in flags.values()):
            raise Refusal(MailboxCategory.DRAFT_PROTECTED)
        client = self._box.client
        if _MOVE not in announced:
            return ImapCopyExpunge(client).run(uids, encode_folder(to_folder))
        result = client.uid(_MOVE, ",".join(uids), encode_folder(to_folder))
        check_command_status(result, MailboxMoveError)
        return ImapCopyUid.parse(client.response("COPYUID")[1])

    def create_folder(self, name: str) -> None:
        """Create a folder."""
        self._box.folder.create(name)

    def rename(self, folder: str, new_name: str) -> None:
        """Rename a folder."""
        self._box.folder.rename(folder, new_name)

    def append_draft(self, folder: str, raw: bytes) -> str | None:
        """Append a draft; its new uid when the server says it (APPENDUID)."""
        answer = self._box.append(
            raw, folder=folder, flag_set=[MailMessageFlags.DRAFT, MailMessageFlags.SEEN]
        )
        data = answer[1] if isinstance(answer, tuple) and len(answer) > 1 else None
        for item in data or []:
            if isinstance(item, bytes) and (found := _APPENDUID.search(item)):
                return found.group(1).decode()
        return None
