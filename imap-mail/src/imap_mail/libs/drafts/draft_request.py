# ====== Code Summary ======
# DraftRequest: what a client asks a draft to contain, before anything is read; DraftContent:
# the same, checked, with its files read (the mailbox not opened yet).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field

# ====== Local Project Imports ======
from .draft_file import DraftFile
from .message_ref import MessageRef


@dataclass(frozen=True)
class DraftRequest:
    """What a client asks.

    Attributes:
        to (list[str]): Recipients.
        subject (str): The subject.
        body (str): The body in light markup (always: it also gives the text alternative).
        cc (list[str]): Copy recipients.
        bcc (list[str]): Hidden copy recipients.
        html_body (str | None): An HTML fragment replacing the rendered body in the HTML part.
        attachments (list[str]): The files to attach ("outbox/<path>" or "drop/<path>").
        inline_images (list[str]): The images shown inside html_body (same form).
        attach_messages (list[MessageRef]): Messages of the mailbox attached as .eml.
        reply_to (MessageRef | None): The message answered.
        quote_original (bool): Quote the original under a reply.
        signature (bool): Add the mailbox's signature.
        from_address (str | None): One of the configured sender identities.
    """

    to: list[str]
    subject: str
    body: str
    cc: list[str] = field(default_factory=list)
    bcc: list[str] = field(default_factory=list)
    html_body: str | None = None
    attachments: list[str] = field(default_factory=list)
    inline_images: list[str] = field(default_factory=list)
    attach_messages: list[MessageRef] = field(default_factory=list)
    reply_to: MessageRef | None = None
    quote_original: bool = True
    signature: bool = True
    from_address: str | None = None


@dataclass(frozen=True)
class DraftContent:
    """What a draft holds, checked, its files read.

    Attributes:
        request (DraftRequest): The request it comes from.
        sender (str): The From identity, picked from the configured ones.
        attachments (list[DraftFile]): The attached files.
        inline (list[DraftFile]): The images shown inside the HTML body.
    """

    request: DraftRequest
    sender: str
    attachments: list[DraftFile] = field(default_factory=list)
    inline: list[DraftFile] = field(default_factory=list)
