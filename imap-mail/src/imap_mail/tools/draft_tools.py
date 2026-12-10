# ====== Code Summary ======
# DraftTools: the MCP tool create_draft: a new or reply draft, HTML in the mailbox's layout with its
# signature and a text alternative, files read only from the task's outbox and drop folders,
# messages of the mailbox attached as .eml, written into the drafts folder. Nothing is ever sent,
# changed or removed.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.drafts import DraftRequest, DraftWriter, MessageRef
from .tool_texts import TASK, UNTRUSTED, UntrustedAnswer

# ====== Constants ======
_CREATE: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False
)
_MB: Final[int] = 1024 * 1024


@dataclass(frozen=True)
class DraftLimitsText:
    """The limits a description shows, in the units a client reads.

    Attributes:
        max_files (int): Files per draft.
        max_file_bytes (int): Bytes per file.
        max_total_bytes (int): Bytes of all the files.
        max_message_bytes (int): Bytes of the encoded draft.
    """

    max_files: int
    max_file_bytes: int
    max_total_bytes: int
    max_message_bytes: int

    def sentence(self) -> str:
        """The limits as one sentence."""
        return (
            f"At most {self.max_files} files and attached messages together, "
            f"{self.max_file_bytes // _MB} MB each file, "
            f"{self.max_total_bytes // _MB} MB in all, and {self.max_message_bytes // _MB} MB for "
            "the whole encoded draft. "
        )


class DraftTools(ToolSet):
    """Register the draft tool on an MCP server.

    Args:
        writer (DraftWriter): Writes the drafts.
        limits (DraftLimitsText): The limits its description shows.
    """

    _writer: DraftWriter
    _limits: DraftLimitsText

    def __init__(self, writer: DraftWriter, limits: DraftLimitsText) -> None:
        self._writer = writer
        self._limits = limits

    # =======================
    #   Public Methods
    # =======================
    def create_draft(
        self,
        task: str,
        to: list[str],
        subject: str,
        body: str,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
        html_body: str | None = None,
        attachments: list[str] | None = None,
        inline_images: list[str] | None = None,
        attach_messages: list[dict[str, str]] | None = None,
        reply_to_uid: str | None = None,
        reply_to_folder: str = "INBOX",
        quote_original: bool = True,
        signature: bool = True,
        from_address: str | None = None,
    ) -> dict[str, Any]:
        """Write a new draft, or a reply draft."""
        reply = (
            MessageRef.parse({"folder": reply_to_folder, "uid": reply_to_uid})
            if reply_to_uid is not None
            else None
        )
        request = DraftRequest(
            to=list(to),
            subject=subject,
            body=body,
            cc=list(cc or []),
            bcc=list(bcc or []),
            html_body=html_body,
            attachments=list(attachments or []),
            inline_images=list(inline_images or []),
            attach_messages=[MessageRef.parse(item) for item in attach_messages or []],
            reply_to=reply,
            quote_original=bool(quote_original),
            signature=bool(signature),
            from_address=from_address,
        )
        # The names of attached messages come from their subjects: third-party text.
        return UntrustedAnswer.mark(self._writer.create(task, request))

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose the tool on `mcp`, through `boundary`."""
        mcp.tool(
            name="create_draft",
            description=(
                "Create an email draft in the drafts folder. This tool does NOT send anything: "
                "the user reviews and sends it from their own mail client. Every draft is HTML "
                "(the mailbox's clean layout and signature) with a plain-text alternative. body "
                "(always required) is Markdown, turned into the mail's formatting: '# ' title, "
                "'## ' subtitle, a blank line between paragraphs, '- ' bullets, '1. ' numbered "
                "items (indented for a sub-list), tables ('| a | b |' then '|---|---|'), "
                "**bold**, *italic*, ~~struck~~, `code`, ``` code blocks, '---' rule, "
                "[text](https://...), '> ' quoted lines. Write a short mail as plain sentences: "
                "lists for several items, a table to compare figures, titles only for a long "
                "mail. Never write HTML in body. html_body, "
                "optional, replaces the rendered body in the HTML part only (special layouts "
                "Markdown cannot give); no script, form, iframe, on...= attribute or remote "
                "image: each image "
                'it shows is given in inline_images and shown with <img src="cid:<file name>" '
                'width="..." height="..."> (in <file name>, characters other than letters, '
                "digits, '.', '_' and '-' become '-'). For Outlook: both image sizes, inline "
                "styles and tables only, no <style>, flex or grid. "
                "attachments and inline_images name files of your task only: 'outbox/<path>' for "
                "a file you put in your task's outbox folder, 'drop/<path>' for a file "
                "save_attachments wrote (its draft_path). Allowed: pdf, images (png, jpg, gif, "
                "webp), office documents, txt, csv, md, ics, zip. attach_messages (at most 5, "
                'each {"folder": ..., "uid": ...}) attaches messages of the mailbox as .eml. '
                + self._limits.sentence()
                + "For a reply pass reply_to_uid (and reply_to_folder) of the original: the "
                "thread headers are set, 'Re: ' is added to the subject unless present, and the "
                "original is quoted under the draft (quote_original=false to leave it out); "
                "recipients are yours to give. signature=false leaves the mailbox's signature "
                "out. from_address may select one of the configured sender identities; omitted, "
                "the default one is used. No tool changes or deletes a draft: to correct one, "
                "create the corrected draft and say which earlier draft to delete. "
                + TASK
                + "The answer names attached messages after their subjects. "
                + UNTRUSTED
            ),
            annotations=_CREATE,
        )(boundary.wrap(self.create_draft))
