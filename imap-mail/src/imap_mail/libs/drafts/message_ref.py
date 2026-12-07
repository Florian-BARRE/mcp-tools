# ====== Code Summary ======
# MessageRef: a message of the mailbox a draft attaches as .eml, `{"folder": ..., "uid": ...}` as
# the client gives it, checked before the mailbox is opened.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..mailbox_access import MessageUid
from .draft_category import DraftCategory


@dataclass(frozen=True)
class MessageRef:
    """A message to attach.

    Attributes:
        folder (str): Its folder (full path).
        uid (str): Its uid (checked).
    """

    folder: str
    uid: str

    @classmethod
    def parse(cls, raw: object) -> MessageRef:
        """Check one entry of attach_messages.

        Raises:
            Refusal: BAD_MESSAGE_REF, BAD_UID.
        """
        if not isinstance(raw, dict) or set(raw) != {"folder", "uid"}:
            raise Refusal(DraftCategory.BAD_MESSAGE_REF)
        folder = raw["folder"]
        if not isinstance(folder, str) or not folder:
            raise Refusal(DraftCategory.BAD_MESSAGE_REF)
        return cls(folder=folder, uid=MessageUid.parse(raw["uid"]).value)
