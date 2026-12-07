# ====== Code Summary ======
# ReadingTools: the read-only MCP tools of the mailbox: list_folders, folder_status,
# list_messages, list_headers, search_messages and get_message. Folders are examined read-only and
# messages fetched with BODY.PEEK: nothing is ever marked read, flagged, moved or deleted.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.reading import FolderReader, MessageReader, SearchQueryBuilder
from .tool_texts import UNTRUSTED, UntrustedAnswer

# ====== Constants ======
_READ: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True
)
_INBOX: Final[str] = "INBOX"
_ROW: Final[str] = (
    "Each message: uid, date, from, to (first 5), subject, size, seen, flagged, answered, draft. "
    "Uids are per folder. "
)


class ReadingTools(ToolSet):
    """Register the reading tools on an MCP server.

    Args:
        folders (FolderReader): Reads the folders.
        messages (MessageReader): Reads the messages.
        queries (SearchQueryBuilder): Checks search criteria.
    """

    _folders: FolderReader
    _messages: MessageReader
    _queries: SearchQueryBuilder

    def __init__(
        self, folders: FolderReader, messages: MessageReader, queries: SearchQueryBuilder
    ) -> None:
        self._folders = folders
        self._messages = messages
        self._queries = queries

    # =======================
    #   Public Methods
    # =======================
    def list_folders(self, with_counts: bool = False) -> dict[str, Any]:
        """Every folder."""
        return UntrustedAnswer.mark(self._folders.list_folders(with_counts))

    def folder_status(self, folder: str = _INBOX) -> dict[str, Any]:
        """The counters of one folder."""
        return self._folders.folder_status(folder)

    def list_messages(
        self, folder: str = _INBOX, limit: int = 20, offset: int = 0, unseen_only: bool = False
    ) -> dict[str, Any]:
        """The messages of a folder, newest first."""
        return UntrustedAnswer.mark(
            self._messages.list_messages(folder, limit, offset, unseen_only)
        )

    def list_headers(
        self,
        folder: str = _INBOX,
        offset: int = 0,
        limit: int = 100,
        extra_headers: list[str] | None = None,
    ) -> dict[str, Any]:
        """The messages of a folder, oldest first."""
        return UntrustedAnswer.mark(
            self._messages.list_headers(folder, offset, limit, extra_headers)
        )

    def search_messages(
        self,
        folder: str = _INBOX,
        sender: str | None = None,
        recipient: str | None = None,
        subject: str | None = None,
        text: str | None = None,
        header_name: str | None = None,
        header_value: str = "",
        since: str | None = None,
        before: str | None = None,
        seen: bool | None = None,
        flagged: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """The messages matching the criteria, newest first."""
        query = self._queries.build(
            sender=sender,
            recipient=recipient,
            subject=subject,
            text=text,
            header_name=header_name,
            header_value=header_value,
            since=since,
            before=before,
            seen=seen,
            flagged=flagged,
        )
        return UntrustedAnswer.mark(self._messages.search(folder, query, limit, offset))

    def get_message(
        self, folder: str, uid: str, max_body_chars: int = 20_000, body_offset: int = 0
    ) -> dict[str, Any]:
        """One message, its body in pages."""
        return UntrustedAnswer.mark(
            self._messages.get_message(folder, uid, max_body_chars, body_offset)
        )

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the tools on `mcp`, each through `boundary`."""
        tools = (
            (
                self.list_folders,
                "List every folder: name (the full path every other tool takes), delimiter, "
                "selectable, special (inbox, drafts, sent, trash, junk, archive, all, or null). "
                "with_counts adds messages and unseen to each selectable folder (up to 500 "
                "folders). " + UNTRUSTED,
            ),
            (
                self.folder_status,
                "Counters of one folder without reading any message: messages, unseen, uidnext, "
                "uidvalidity (when it changes, the folder's uids were renumbered).",
            ),
            (
                self.list_messages,
                "List the messages of a folder, newest first: limit 1 to 100, offset to page "
                "(offsets shift when new mail arrives; list_headers does not), unseen_only. "
                "Returns total, offset, count, messages. " + _ROW + UNTRUSTED,
            ),
            (
                self.list_headers,
                "Page through a whole folder oldest first: offset from 0, limit 1 to 500; new mail "
                "appends at the end, so it does not shift the offsets, but a message moved or "
                "deleted meanwhile shifts the next ones by one (a row may be skipped: compare "
                "uids). extra_headers (at most "
                "10 names, e.g. List-Id) adds those headers to each message. " + _ROW + UNTRUSTED,
            ),
            (
                self.search_messages,
                "Server-side search in one folder, newest first. At least one criterion: sender, "
                "recipient, subject, text (substrings, case-insensitive), header_name with an "
                "optional header_value (empty: the header exists, e.g. List-Unsubscribe), since "
                "and before (YYYY-MM-DD, before excluded), seen and flagged (true or false). "
                "limit 1 to 100, offset to page. " + _ROW + UNTRUSTED,
            ),
            (
                self.get_message,
                "Read one message without marking it read: from, to, cc, reply_to, date, "
                "subject, message_id, in_reply_to, references, seen, flagged, answered, the body "
                "as text (the plain part, else the HTML converted) in pages of max_body_chars "
                "(1 to 100000) from body_offset (next_offset gives the next page, null at the "
                "end), and its attachments as list_attachments numbers them (never their "
                "content). " + UNTRUSTED,
            ),
        )
        for function, description in tools:
            mcp.tool(name=function.__name__, description=description, annotations=_READ)(
                boundary.wrap(function)
            )
