# ====== Code Summary ======
# SampleSession: the MailboxSession contract over the in-memory folders of a SampleMailbox, with
# the same refusals as the IMAP session (unknown folder or message, message too large, a server
# without MOVE). Search matches substrings of the parsed headers and text, as a server would.
# Test and smoke-image code only.

# ====== Standard Library Imports ======
from __future__ import annotations

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from typing import cast

# ====== Third-Party Library Imports ======
from imap_mail.libs.mailbox_access import (
    FolderInfo,
    FolderStatus,
    MailboxCategory,
    MailboxSession,
    MessageRow,
    MessageSummary,
    PageRequest,
    RawMessage,
    RowPage,
    SearchQuery,
)
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .sample_folder import SampleFolder, SampleMessage


class SampleSession(MailboxSession):
    """One session on in-memory folders.

    Args:
        folders (dict[str, SampleFolder]): The folders, by full name (changed in place).
        max_message_bytes (int): The largest message fetched whole.
        can_move (bool): Whether the « server » announces MOVE.
        bodies_read (list[tuple[str, str]] | None): Where each body read is recorded.
    """

    def __init__(
        self,
        folders: dict[str, SampleFolder],
        max_message_bytes: int,
        can_move: bool = True,
        bodies_read: list[tuple[str, str]] | None = None,
    ) -> None:
        self._folders = folders
        self._max_message_bytes = max_message_bytes
        self._can_move = can_move
        self._bodies_read = bodies_read if bodies_read is not None else []

    # =======================
    #   Private Methods
    # =======================
    def _folder(self, name: str) -> SampleFolder:
        if name not in self._folders:
            raise Refusal(MailboxCategory.FOLDER_NOT_FOUND)
        return self._folders[name]

    def _message(self, folder: str, uid: str) -> SampleMessage:
        stored = self._folder(folder).messages.get(uid)
        if stored is None:
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        return stored

    @staticmethod
    def _parsed(raw: bytes) -> EmailMessage:
        return cast(EmailMessage, BytesParser(policy=policy.default).parsebytes(raw))

    @classmethod
    def _summary(cls, uid: str, raw: bytes) -> MessageSummary:
        headers = cls._parsed(raw)
        date = headers.get("Date")
        return MessageSummary(
            uid=uid,
            date=parsedate_to_datetime(str(date)) if date else None,
            sender=str(headers.get("From") or ""),
            subject=str(headers.get("Subject") or ""),
        )

    @classmethod
    def _row(cls, uid: str, stored: SampleMessage, extra: tuple[str, ...]) -> MessageRow:
        parsed = cls._parsed(stored.raw)
        summary = cls._summary(uid, stored.raw)
        return MessageRow(
            uid=uid,
            date=summary.date,
            sender=summary.sender,
            to=tuple(str(parsed.get("To") or "").split(", ")) if parsed.get("To") else (),
            subject=summary.subject,
            size=len(stored.raw),
            flags=stored.flags(),
            headers={name: [str(parsed[name])] for name in extra if parsed.get(name) is not None},
        )

    @classmethod
    def _matches(cls, stored: SampleMessage, query: SearchQuery) -> bool:
        parsed = cls._parsed(stored.raw)

        def has(header: str, wanted: str | None) -> bool:
            return wanted is None or wanted.lower() in str(parsed.get(header) or "").lower()

        date = parsed.get("Date")
        day = parsedate_to_datetime(str(date)).date() if date else None
        checks = [
            has("From", query.sender),
            has("To", query.recipient),
            has("Subject", query.subject),
            query.text is None
            or query.text.lower() in stored.raw.decode("utf-8", "replace").lower(),
            query.header is None or has(query.header[0], query.header[1] or ""),
            query.since is None or (day is not None and day >= query.since),
            query.before is None or (day is not None and day < query.before),
            query.seen is None or stored.seen is query.seen,
            query.flagged is None or stored.flagged is query.flagged,
        ]
        if query.header is not None and parsed.get(query.header[0]) is None:
            return False
        return all(checks)

    # =======================
    #   Reading
    # =======================
    def folders(self) -> list[FolderInfo]:
        """Every folder."""
        return [
            FolderInfo(name=name, flags=folder.flags, delim="/")
            for name, folder in self._folders.items()
        ]

    def status(self, folder: str) -> FolderStatus:
        """The counters of one folder."""
        found = self._folder(folder)
        return FolderStatus(
            messages=len(found.messages),
            unseen=sum(not stored.seen for stored in found.messages.values()),
            uidnext=int(found.next_uid()),
            uidvalidity=found.uidvalidity,
        )

    def page(self, folder: str, request: PageRequest) -> RowPage:
        """One page of the matching messages."""
        messages = self._folder(folder).messages
        uids = sorted(
            (uid for uid, stored in messages.items() if self._matches(stored, request.query)),
            key=int,
            reverse=request.newest_first,
        )
        chosen = uids[request.offset : request.offset + request.limit]
        rows = [self._row(uid, messages[uid], request.extra_headers) for uid in chosen]
        return RowPage(total=len(uids), rows=rows)

    def fetch(self, folder: str, uid: str, max_bytes: int | None = None) -> RawMessage:
        """One message, refused from its size before its body is read."""
        stored = self._message(folder, uid)
        if len(stored.raw) > min(self._max_message_bytes, max_bytes or self._max_message_bytes):
            raise Refusal(MailboxCategory.MESSAGE_TOO_LARGE)
        self._bodies_read.append((folder, uid))
        summary = self._summary(uid, stored.raw)
        return RawMessage(
            uid=uid,
            folder=folder,
            raw=stored.raw,
            subject=summary.subject,
            sender=summary.sender,
            date=summary.date,
            flags=stored.flags(),
        )

    def flagged(self, folder: str, limit: int) -> list[MessageSummary]:
        """The flagged messages, newest uid first."""
        messages = self._folder(folder).messages
        uids = sorted((uid for uid in messages if messages[uid].flagged), key=int, reverse=True)
        return [self._summary(uid, messages[uid].raw) for uid in uids[:limit]]

    def thread_headers(self, folder: str, uid: str) -> tuple[str | None, list[str]]:
        """In-Reply-To: the original's Message-ID; References: its chain, then its Message-ID."""
        headers = self._parsed(self._message(folder, uid).raw)
        message_id = str(headers.get("Message-ID") or "").strip() or None
        references = str(headers.get("References") or "").split()
        return message_id, [*references, *([message_id] if message_id else [])]

    # =======================
    #   Writing
    # =======================
    def move(self, folder: str, uids: list[str], to_folder: str) -> dict[str, str] | None:
        """Move messages, all or none; the new uids."""
        if not self._can_move:
            raise Refusal(MailboxCategory.MOVE_UNSUPPORTED)
        source = self._folder(folder)
        target = self._folder(to_folder)
        if not set(uids) <= set(source.messages):
            raise Refusal(MailboxCategory.MESSAGE_NOT_FOUND)
        if any(source.messages[uid].draft for uid in uids):
            raise Refusal(MailboxCategory.DRAFT_PROTECTED)
        uid_map: dict[str, str] = {}
        for uid in uids:
            new_uid = target.next_uid()
            target.messages[new_uid] = source.messages.pop(uid)
            uid_map[uid] = new_uid
        return uid_map

    def create_folder(self, name: str) -> None:
        """Create a folder."""
        self._folders[name] = SampleFolder()

    def rename(self, folder: str, new_name: str) -> None:
        """Rename a folder."""
        self._folders[new_name] = self._folders.pop(folder)

    def append_draft(self, folder: str, raw: bytes) -> str | None:
        """Keep the draft in memory."""
        target = self._folder(folder)
        uid = target.next_uid()
        target.messages[uid] = SampleMessage(raw=raw, draft=True, seen=True)
        return uid
