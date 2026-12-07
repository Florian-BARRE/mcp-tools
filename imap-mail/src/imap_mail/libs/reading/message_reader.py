# ====== Code Summary ======
# MessageReader: the message lists of a folder (newest first, or oldest first, whose offsets new
# mail does not shift; a message removed meanwhile does), the server-side search, and one message
# read in pages. Every argument is checked before the mailbox is opened; every list is bounded;
# nothing is ever marked read.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import Mailbox, MessageUid, PageRequest, RowPage, SearchQuery
from .list_bounds import ListBounds
from .message_view import MessageView
from .reading_category import ReadingCategory

# ====== Constants ======
MAX_LIST_LIMIT: Final[int] = 100
MAX_HEADERS_LIMIT: Final[int] = 500
MAX_BODY_CHARS: Final[int] = 100_000


class MessageReader(LoggerClass):
    """Read the messages of one mailbox.

    Args:
        mailbox (Mailbox): The mailbox read.
        view (MessageView): Builds the view of one message.
    """

    _mailbox: Mailbox
    _view: MessageView

    def __init__(self, mailbox: Mailbox, view: MessageView) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox
        self._view = view

    # =======================
    #   Private Methods
    # =======================
    def _page(self, operation: str, folder: str, request: PageRequest) -> dict[str, Any]:
        self.logger.info(f"START {operation} (offset={request.offset}, limit={request.limit})")
        with self._mailbox.open() as session:
            page: RowPage = session.page(folder, request)
        self.logger.info(f"END {operation} (total={page.total}, count={len(page.rows)})")
        with_headers = bool(request.extra_headers)
        return {
            "folder": folder,
            "total": page.total,
            "offset": request.offset,
            "count": len(page.rows),
            "messages": [row.describe(with_headers) for row in page.rows],
        }

    # =======================
    #   Public Methods
    # =======================
    def list_messages(
        self, folder: str, limit: int, offset: int, unseen_only: bool
    ) -> dict[str, Any]:
        """The messages of a folder, newest first.

        Raises:
            Refusal: BAD_LIMIT, BAD_OFFSET, FOLDER_NOT_FOUND, MAILBOX_UNAVAILABLE.
        """
        request = PageRequest(
            query=SearchQuery(seen=False) if unseen_only else SearchQuery(),
            offset=ListBounds.offset(offset),
            limit=ListBounds.limit(limit, MAX_LIST_LIMIT),
            newest_first=True,
        )
        return self._page("list_messages", folder, request)

    def list_headers(
        self, folder: str, offset: int, limit: int, extra_headers: list[str] | None
    ) -> dict[str, Any]:
        """The messages of a folder, oldest first: new mail does not shift the offsets (a message
        moved or deleted meanwhile does).

        Raises:
            Refusal: BAD_LIMIT, BAD_OFFSET, TOO_MANY_HEADERS, FOLDER_NOT_FOUND,
                MAILBOX_UNAVAILABLE.
        """
        request = PageRequest(
            offset=ListBounds.offset(offset),
            limit=ListBounds.limit(limit, MAX_HEADERS_LIMIT),
            newest_first=False,
            extra_headers=ListBounds.header_names(extra_headers),
        )
        return self._page("list_headers", folder, request)

    def search(self, folder: str, query: SearchQuery, limit: int, offset: int) -> dict[str, Any]:
        """The messages matching `query`, newest first.

        Raises:
            Refusal: NO_CRITERION, BAD_LIMIT, BAD_OFFSET, FOLDER_NOT_FOUND, MAILBOX_UNAVAILABLE.
        """
        if query.is_empty():
            raise Refusal(ReadingCategory.NO_CRITERION)
        request = PageRequest(
            query=query,
            offset=ListBounds.offset(offset),
            limit=ListBounds.limit(limit, MAX_LIST_LIMIT),
            newest_first=True,
        )
        return self._page("search_messages", folder, request)

    def get_message(
        self, folder: str, uid: str, max_body_chars: int, body_offset: int
    ) -> dict[str, Any]:
        """One message: headers, flags, a page of its body, its attachments (no content).

        Raises:
            Refusal: BAD_UID, BAD_BODY_SIZE, FOLDER_NOT_FOUND, MESSAGE_NOT_FOUND,
                MESSAGE_TOO_LARGE, MAILBOX_UNAVAILABLE.
        """
        checked = MessageUid.parse(uid)
        try:
            chars = ListBounds.limit(max_body_chars, MAX_BODY_CHARS)
            offset = ListBounds.offset(body_offset)
        except Refusal:
            raise Refusal(ReadingCategory.BAD_BODY_SIZE) from None
        self.logger.info(f"START get_message (max_body_chars={chars}, body_offset={offset})")
        with self._mailbox.open() as session:
            message = session.fetch(folder, checked.value)
        view = self._view.view(message, offset, chars)
        self.logger.info(f"END get_message (bytes={len(message.raw)})")
        return view
