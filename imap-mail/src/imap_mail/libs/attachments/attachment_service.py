# ====== Code Summary ======
# AttachmentService: what the attachment tools do: read one message from the mailbox, find its
# attachments, list them or save some of them into the task's drop folder. It reads the mailbox
# and writes local files only: nothing is sent, deleted, moved or flagged.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal, TaskId

# ====== Local Project Imports ======
from ..mailbox_access import Mailbox, MessageUid, RawMessage
from .attachment_category import AttachmentCategory
from .attachment_extractor import AttachmentExtractor
from .attachment_part import AttachmentPart
from .attachment_saver import AttachmentSaver


class AttachmentService(LoggerClass):
    """List and save the attachments of messages.

    Args:
        mailbox (Mailbox): The mailbox read.
        extractor (AttachmentExtractor): Finds the attachments of a message.
        saver (AttachmentSaver): Writes them into the tasks' drop folders.
    """

    _mailbox: Mailbox
    _extractor: AttachmentExtractor
    _saver: AttachmentSaver

    def __init__(
        self, mailbox: Mailbox, extractor: AttachmentExtractor, saver: AttachmentSaver
    ) -> None:
        LoggerClass.__init__(self)
        self._mailbox = mailbox
        self._extractor = extractor
        self._saver = saver

    # =======================
    #   Private Methods
    # =======================
    def _read(self, folder: str, uid: str) -> tuple[RawMessage, list[AttachmentPart]]:
        """The message and its attachments."""
        checked = MessageUid.parse(uid)
        with self._mailbox.open() as session:
            message = session.fetch(folder, checked.value)
        return message, self._extractor.extract(message.raw)

    @staticmethod
    def _header(message: RawMessage) -> dict[str, Any]:
        """The message's fields every answer repeats."""
        return {
            "folder": message.folder,
            "uid": message.uid,
            "subject": message.subject,
            "from": message.sender,
            "date": message.date.isoformat() if message.date else None,
        }

    @staticmethod
    def _pick(parts: list[AttachmentPart], indexes: list[int] | None) -> list[AttachmentPart]:
        """The attachments asked for (all when `indexes` is empty)."""
        if not parts:
            raise Refusal(AttachmentCategory.NO_ATTACHMENT)
        if not indexes:
            return parts
        wanted = set(indexes)
        if not wanted <= {part.index for part in parts}:
            raise Refusal(AttachmentCategory.UNKNOWN_INDEX)
        return [part for part in parts if part.index in wanted]

    # =======================
    #   Public Methods
    # =======================
    def list_attachments(self, folder: str, uid: str) -> dict[str, Any]:
        """The attachments of one message, without their content.

        Raises:
            Refusal: BAD_UID, FOLDER_NOT_FOUND, MESSAGE_NOT_FOUND, MESSAGE_TOO_LARGE,
                MAILBOX_UNAVAILABLE.
        """
        message, parts = self._read(folder, uid)
        return {**self._header(message), "attachments": [part.describe() for part in parts]}

    def save_attachments(
        self, task: str, folder: str, uid: str, indexes: list[int] | None = None
    ) -> dict[str, Any]:
        """Save some or all attachments of one message into the task's drop folder.

        Raises:
            Refusal: BAD_TASK (checked before the mailbox is read), the refusals of
                `list_attachments`, NO_ATTACHMENT, UNKNOWN_INDEX, NO_FREE_NAME, a CommonCategory
                of the drop area.
        """
        task_id = TaskId.parse(task)
        message, parts = self._read(folder, uid)
        chosen = self._pick(parts, indexes)
        target = self._saver.message_folder(message.date, message.subject, message.uid)
        outcomes = self._saver.save(task_id.value, target, chosen)
        return {
            **self._header(message),
            "task": task_id.value,
            "relative_directory": target,
            "files": [outcome.describe() for outcome in outcomes],
        }
