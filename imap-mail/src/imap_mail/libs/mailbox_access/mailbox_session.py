# ====== Code Summary ======
# MailboxSession: the contract of one open connection to a mailbox, the only operations this
# server needs: read folders, counters and messages (never marking anything read), move messages
# between folders, create and rename a folder, append a draft. There is no operation to send,
# delete, expunge, flag or mark a message, nor to delete or empty a folder: the contract itself
# keeps those guarantees.

# ====== Standard Library Imports ======
from __future__ import annotations

from abc import ABC, abstractmethod

# ====== Local Project Imports ======
from .folder_info import FolderInfo
from .folder_status import FolderStatus
from .message_row import RowPage
from .message_summary import MessageSummary
from .page_request import PageRequest
from .raw_message import RawMessage


class MailboxSession(ABC):
    """One open connection to a mailbox (opened by `Mailbox.open()`).

    Every method may also raise Refusal(MAILBOX_UNAVAILABLE).
    """

    # =======================
    #   Reading
    # =======================
    @abstractmethod
    def folders(self) -> list[FolderInfo]:
        """Every folder of the mailbox.

        Raises:
            Refusal: TOO_MANY_FOLDERS beyond the session's ceiling.
        """

    @abstractmethod
    def status(self, folder: str) -> FolderStatus:
        """The counters of one folder, without selecting it.

        Raises:
            Refusal: FOLDER_NOT_FOUND.
        """

    @abstractmethod
    def page(self, folder: str, request: PageRequest) -> RowPage:
        """One page of the messages of `folder` matching the request, headers and flags only.

        Raises:
            Refusal: FOLDER_NOT_FOUND.
        """

    @abstractmethod
    def fetch(self, folder: str, uid: str, max_bytes: int | None = None) -> RawMessage:
        """One message, without marking it as read, refused from its announced size before its
        body is read when over the session's limit or `max_bytes`.

        Args:
            folder (str): Its folder (full path).
            uid (str): Its uid (digits, checked by the caller).
            max_bytes (int | None): A lower limit for this read (a draft's remaining budget).

        Raises:
            Refusal: FOLDER_NOT_FOUND, MESSAGE_NOT_FOUND, MESSAGE_TOO_LARGE.
        """

    @abstractmethod
    def flagged(self, folder: str, limit: int) -> list[MessageSummary]:
        """The flagged messages of one folder, newest first, headers only.

        Raises:
            Refusal: FOLDER_NOT_FOUND.
        """

    @abstractmethod
    def thread_headers(self, folder: str, uid: str) -> tuple[str | None, list[str]]:
        """The In-Reply-To and References a reply to this message carries.

        Raises:
            Refusal: FOLDER_NOT_FOUND, MESSAGE_NOT_FOUND.
        """

    # =======================
    #   Writing
    # =======================
    @abstractmethod
    def move(self, folder: str, uids: list[str], to_folder: str) -> dict[str, str] | None:
        """Move messages: IMAP MOVE when announced, else a proved COPY then UID EXPUNGE (UIDPLUS).

        Args:
            folder (str): Where they are.
            uids (list[str]): Their uids (digits, checked by the caller).
            to_folder (str): An existing folder (checked by the caller).

        Returns:
            dict[str, str] | None: Source uid → new uid, when the server says it.

        Raises:
            Refusal: MOVE_UNSUPPORTED (no MOVE nor UIDPLUS: nothing sent), MOVE_NOT_CONFIRMED (copy
                not proved or originals not removed: they stay), FOLDER_NOT_FOUND,
                MESSAGE_NOT_FOUND (a uid absent:
                nothing moved), DRAFT_PROTECTED (a message flagged \\Draft: nothing moved).
        """

    @abstractmethod
    def create_folder(self, name: str) -> None:
        """Create a folder (name checked by the caller)."""

    @abstractmethod
    def rename(self, folder: str, new_name: str) -> None:
        """Rename a folder (checked by the caller); its messages and sub-folders follow."""

    @abstractmethod
    def append_draft(self, folder: str, raw: bytes) -> str | None:
        """Append a message to `folder` flagged \\Draft and \\Seen.

        Returns:
            str | None: Its new uid, when the server tells it.

        Raises:
            Refusal: FOLDER_NOT_FOUND.
        """
