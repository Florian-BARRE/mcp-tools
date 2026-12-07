# ====== Code Summary ======
# DraftWriter: writes drafts into the mailbox's drafts folder (IMAP APPEND, flags \Draft \Seen): a
# new draft or a reply (threading headers, « Re: », the original quoted), HTML laid out with the
# mailbox's signature plus its text alternative, files from the task's folders, and messages of
# the mailbox attached as .eml, each refused from its announced size against what is left of the
# draft's budget before its body is read. Everything that needs no mailbox is checked first;
# the encoded message is bounded before anything is written. It only appends: nothing is ever
# sent, changed or removed in the mailbox.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from email.message import Message
from email.policy import SMTP
from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import CommonCategory, Refusal, TaskId

# ====== Local Project Imports ======
from ..addresses import AddressParser, HeaderValueError, SenderIdentities
from ..mailbox_access import DraftsFolder, Mailbox, MailboxCategory, MailboxSession, RawMessage
from ..mime import MessageText
from .draft_category import DraftCategory
from .draft_composer import AttachedFile, DraftComposer
from .draft_file_reader import DraftFileReader
from .draft_headers import DraftHeaders
from .draft_renderer import DraftRenderer, PreparedBody
from .draft_request import DraftContent, DraftRequest

# ====== Constants ======
MAX_SUBJECT_CHARS: Final[int] = 500
MAX_BODY_CHARS: Final[int] = 500_000
MAX_ATTACHED_MESSAGES: Final[int] = 5
_EML_UNSAFE: Final[re.Pattern[str]] = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')
_EML_NAME_CHARS: Final[int] = 80


class DraftWriter(LoggerClass):
    """Write drafts into one mailbox.

    Args:
        mailbox (Mailbox): The mailbox written into.
        identities (SenderIdentities): The configured sender identities.
        drafts_folder (str | None): The drafts folder; None finds the \\Drafts folder.
        reader (DraftFileReader): Reads the files of a draft from the task's folders.
        renderer (DraftRenderer): Renders the bodies.
        max_message_bytes (int): The largest draft written, encoded (the provider's limit).
    """

    _mailbox: Mailbox
    _identities: SenderIdentities
    _drafts_folder: str | None
    _reader: DraftFileReader
    _renderer: DraftRenderer
    _max_message_bytes: int

    def __init__(
        self,
        mailbox: Mailbox,
        identities: SenderIdentities,
        drafts_folder: str | None,
        reader: DraftFileReader,
        renderer: DraftRenderer,
        max_message_bytes: int,
    ) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox
        self._identities = identities
        self._drafts_folder = drafts_folder
        self._reader = reader
        self._renderer = renderer
        self._max_message_bytes = max_message_bytes

    # =======================
    #   Private Methods
    # =======================
    def _content(self, task: TaskId, request: DraftRequest) -> DraftContent:
        """The checked content, its files read (before any IMAP connection)."""
        try:
            sender = self._identities.resolve(request.from_address)
        except HeaderValueError:
            raise Refusal(DraftCategory.SENDER_NOT_ALLOWED) from None
        if not request.to:
            raise Refusal(DraftCategory.NO_RECIPIENT)
        if len(request.subject) > MAX_SUBJECT_CHARS:
            raise Refusal(DraftCategory.SUBJECT_TOO_LONG)
        if max(len(request.body), len(request.html_body or "")) > MAX_BODY_CHARS:
            raise Refusal(DraftCategory.BODY_TOO_LONG)
        if len(request.attach_messages) > MAX_ATTACHED_MESSAGES:
            raise Refusal(DraftCategory.TOO_MANY_MESSAGES)
        files, images = self._reader.read(
            task.value,
            request.attachments,
            request.inline_images,
            reserved_files=len(request.attach_messages),
        )
        return DraftContent(request=request, sender=sender, attachments=files, inline=images)

    def _folder(self, session: MailboxSession) -> str:
        """The configured drafts folder, else the one flagged \\Drafts, else « Drafts »."""
        if self._drafts_folder:
            return self._drafts_folder
        return DraftsFolder().name(session.folders())

    @staticmethod
    def _eml(message: RawMessage) -> tuple[str, Message]:
        """The file name and the parsed message of an attached message."""
        name = _EML_UNSAFE.sub("-", message.subject).strip(" .-")[:_EML_NAME_CHARS]
        return f"{name or 'message'}.eml", MessageText.parse(message.raw)

    def _attached(self, session: MailboxSession, content: DraftContent) -> list[RawMessage]:
        """The messages to attach, each refused from its announced size before its body is
        read: over the per-file limit, or over what the files left of the draft's total."""
        limits = self._reader.limits
        files = sum(len(item.data) for item in [*content.attachments, *content.inline])
        remaining = limits.max_total_bytes - files
        messages = []
        for ref in content.request.attach_messages:
            bound = min(limits.max_file_bytes, remaining)
            if bound <= 0:
                raise Refusal(DraftCategory.TOTAL_TOO_LARGE)
            try:
                message = session.fetch(ref.folder, ref.uid, max_bytes=bound)
            except Refusal as refusal:
                if refusal.category is not MailboxCategory.MESSAGE_TOO_LARGE:
                    raise
                if bound == limits.max_file_bytes:
                    raise Refusal(CommonCategory.TOO_LARGE) from None
                raise Refusal(DraftCategory.TOTAL_TOO_LARGE) from None
            remaining -= len(message.raw)
            messages.append(message)
        return messages

    def _write(
        self, session: MailboxSession, content: DraftContent, prepared: PreparedBody
    ) -> dict[str, Any]:
        """Read what the draft needs from the mailbox, compose it and append it."""
        request = content.request
        reply = request.reply_to
        thread: tuple[str | None, list[str]] = (None, [])
        original = None
        if reply is not None:
            thread = session.thread_headers(reply.folder, reply.uid)
            if request.quote_original:
                original = session.fetch(reply.folder, reply.uid)
        messages = self._attached(session, content)
        folder = self._folder(session)
        subject = DraftHeaders.reply_subject(request.subject) if reply else request.subject
        headers = DraftHeaders().build(
            content.sender, request.to, request.cc, request.bcc, subject, thread
        )
        draft = DraftComposer().compose(
            headers,
            self._renderer.finish(prepared, original),
            prepared.related,
            [AttachedFile(item.filename, item.kind, item.data) for item in content.attachments],
            [self._eml(message) for message in messages],
        )
        # The SMTP policy writes CRLF line endings, as the IMAP APPEND literal requires.
        raw = draft.as_bytes(policy=SMTP)
        if len(raw) > self._max_message_bytes:
            raise Refusal(DraftCategory.DRAFT_TOO_LARGE)
        new_uid = session.append_draft(folder, raw)
        self.logger.info(
            f"END create_draft (files={len(content.attachments)}, inline={len(content.inline)}, "
            f"messages={len(messages)}, bytes={len(raw)})"
        )
        return {
            "folder": folder,
            "message_id": str(draft["Message-ID"]),
            "draft_uid": new_uid,
            "subject": subject,
            "attached_messages": [
                {"folder": ref.folder, "uid": ref.uid, "filename": self._eml(message)[0]}
                for ref, message in zip(request.attach_messages, messages, strict=True)
            ],
            "quoted": original is not None,
        }

    # =======================
    #   Public Methods
    # =======================
    def create(self, task: str, request: DraftRequest) -> dict[str, Any]:
        """Write a new draft, or a reply draft when `request.reply_to` is given.

        Args:
            task (str): The client's task id: its files are read from its folders only.
            request (DraftRequest): What the draft holds.

        Returns:
            dict[str, Any]: Where the draft is and what it holds, never the files' content.

        Raises:
            Refusal: BAD_TASK, a DraftCategory, a refusal of the task folders, FOLDER_NOT_FOUND,
                MESSAGE_NOT_FOUND, MESSAGE_TOO_LARGE, MAILBOX_UNAVAILABLE.
        """
        task_id = TaskId.parse(task)
        self.logger.info(
            f"START create_draft (reply={request.reply_to is not None}, "
            f"messages={len(request.attach_messages)})"
        )
        content = self._content(task_id, request)
        domain = AddressParser.parse(content.sender).domain
        signature = request.signature and self._renderer.has_signature
        prepared = self._renderer.prepare(
            request.body, request.html_body, content.inline, signature, domain
        )
        with self._mailbox.open() as session:
            written = self._write(session, content, prepared)
        return {
            "saved": True,
            **written,
            "from": content.sender,
            "to": list(request.to),
            "cc": list(request.cc),
            "html": True,
            "signature": signature,
            "attachments": [item.describe() for item in content.attachments],
            "inline_images": [item.describe() for item in content.inline],
        }
