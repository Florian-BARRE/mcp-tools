# ====== Code Summary ======
# ImapFetch: the FETCH commands of ImapSession, each bounded by what it asks the server for: rows
# read only the header fields they show, as a partial fetch (`<0.N>`) so a huge header cannot be
# sent whole; a message body is a partial `BODY.PEEK[]<0.limit+1>`, so no more than the limit plus
# one byte is ever transferred; flags and sizes are fetched without any content. Every content
# fetch uses BODY.PEEK: nothing is marked read. Responses are grouped per message and read with
# imap-tools' MailMessage; only the answers to the request are kept: a server may interleave
# unsolicited FETCH responses (flag updates of any message), which carry no UID or no asked
# content and are dropped; a uid answered twice is kept once.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Final

# ====== Third-Party Library Imports ======
from imap_tools import MailMessage
from imap_tools.errors import MailboxFetchError
from imap_tools.utils import check_command_status

# ====== Constants ======
# The most bytes of header fields read per message (a partial fetch: the server stops there).
HEADER_FIELDS_BYTES: Final[int] = 16_384
ROW_FIELDS: Final[tuple[str, ...]] = ("DATE", "FROM", "TO", "SUBJECT")
THREAD_FIELDS: Final[tuple[str, ...]] = ("MESSAGE-ID", "REFERENCES")


class ImapFetch:
    """Bounded FETCH commands on the selected folder.

    Args:
        client (Any): imaplib's client of a logged-in imap-tools MailBox.
    """

    _client: Any

    def __init__(self, client: Any) -> None:
        self._client = client

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _groups(data: Iterable[Any]) -> list[list[Any]]:
        """imaplib's FETCH data, one list per message: a (prefix, literal) tuple and its closing
        bytes, or one bytes item when nothing was a literal (flags, sizes)."""
        groups: list[list[Any]] = []
        for item in data:
            if item is None:
                continue
            if isinstance(item, tuple):
                groups.append([item])
            elif groups and isinstance(groups[-1][0], tuple) and len(groups[-1]) == 1:
                groups[-1].append(item)
            else:
                groups.append([item])
        return groups

    @staticmethod
    def _fields(names: Iterable[str]) -> str:
        """The partial fetch of some header fields."""
        joined = " ".join(dict.fromkeys(name.upper() for name in names))
        return f"BODY.PEEK[HEADER.FIELDS ({joined})]<0.{HEADER_FIELDS_BYTES}>"

    @staticmethod
    def _prefix(group: list[Any]) -> bytes:
        """The non-literal text of one response (the data items' names and small values)."""
        parts = [item[0] if isinstance(item, tuple) else item for item in group]
        return b" ".join(part for part in parts if isinstance(part, bytes)).upper()

    def _messages(
        self,
        result: Any,
        wanted: set[str] | None = None,
        content: bool = False,
        item: bytes = b"UID",
    ) -> list[tuple[MailMessage, bytes]]:
        """The answers to the request: a UID (among `wanted` when given), the asked data item
        `item`, the asked content (a literal) when `content`, each uid once (the last answer
        wins: an update carrying a UID is at least as recent); unsolicited responses without a
        UID or without the asked content are dropped."""
        check_command_status(result, MailboxFetchError)
        found: dict[str, tuple[MailMessage, bytes]] = {}
        for group in self._groups(result[1] or []):
            has_literal = isinstance(group[0], tuple)
            if (content and not has_literal) or item not in self._prefix(group):
                continue
            message = MailMessage(group)
            uid = message.uid
            if not uid or (wanted is not None and uid not in wanted):
                continue
            found[uid] = (message, group[0][1] if has_literal else b"")
        return list(found.values())

    # =======================
    #   Public Methods
    # =======================
    def rows_by_uid(self, uids: list[str], extra: Iterable[str] = ()) -> list[MailMessage]:
        """The rows of these uids: uid, flags, size and the row's header fields."""
        if not uids:
            return []
        parts = f"(UID FLAGS RFC822.SIZE {self._fields((*ROW_FIELDS, *extra))})"
        result = self._client.uid("FETCH", ",".join(uids), parts)
        return [message for message, _ in self._messages(result, set(uids), content=True)]

    def rows_by_number(self, low: int, high: int, extra: Iterable[str] = ()) -> list[MailMessage]:
        """The rows of the messages numbered low..high (sequence numbers, ascending with uids)."""
        if low > high:
            return []
        parts = f"(UID FLAGS RFC822.SIZE {self._fields((*ROW_FIELDS, *extra))})"
        result = self._client.fetch(f"{low}:{high}", parts)
        return [message for message, _ in self._messages(result, content=True)]

    def thread(self, uid: str) -> MailMessage | None:
        """The threading header fields of one message."""
        result = self._client.uid("FETCH", uid, f"(UID {self._fields(THREAD_FIELDS)})")
        found = [message for message, _ in self._messages(result, {uid}, content=True)]
        return found[0] if found else None

    def flags(self, uids: list[str]) -> dict[str, frozenset[str]]:
        """The flags (lower case) of the uids that exist, without any content."""
        if not uids:
            return {}
        result = self._client.uid("FETCH", ",".join(uids), "(UID FLAGS)")
        return {
            str(message.uid): frozenset(flag.lower() for flag in message.flags)
            for message, _ in self._messages(result, set(uids), item=b"FLAGS")
        }

    def size(self, uid: str) -> int | None:
        """The announced size of one message, None when it does not exist."""
        result = self._client.uid("FETCH", uid, "(UID RFC822.SIZE)")
        found = [message for message, _ in self._messages(result, {uid}, item=b"RFC822.SIZE")]
        return int(found[0].size_rfc822 or 0) if found else None

    def body(self, uid: str, limit: int) -> tuple[MailMessage, bytes] | None:
        """One whole message, at most `limit` + 1 bytes transferred; None when absent."""
        result = self._client.uid("FETCH", uid, f"(UID FLAGS BODY.PEEK[]<0.{limit + 1}>)")
        found = self._messages(result, {uid}, content=True)
        return found[0] if found else None
