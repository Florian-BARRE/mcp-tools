# ====== Code Summary ======
# AttachmentTools: the MCP tools list_attachments and save_attachments. Reading a message and
# writing into the task's drop folder are all they can do: no send, no delete, no move, no flag.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from mcp_server_base import ToolBoundary, ToolSet

# ====== Internal Project Imports ======
from ..libs.attachments import AttachmentService
from .tool_texts import TASK, UNTRUSTED, UntrustedAnswer

# ====== Constants ======
_READ: Final[ToolAnnotations] = ToolAnnotations(read_only_hint=True)
_WRITE: Final[ToolAnnotations] = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True
)


class AttachmentTools(ToolSet):
    """Register the attachment tools on an MCP server.

    Args:
        service (AttachmentService): Lists and saves attachments.
    """

    _service: AttachmentService

    def __init__(self, service: AttachmentService) -> None:
        self._service = service

    # =======================
    #   Public Methods
    # =======================
    def list_attachments(self, folder: str, uid: str) -> dict[str, Any]:
        """The attachments of one message, without their content."""
        return UntrustedAnswer.mark(self._service.list_attachments(folder, uid))

    def save_attachments(
        self, task: str, folder: str, uid: str, indexes: list[int] | None = None
    ) -> dict[str, Any]:
        """Write some or all attachments of one message into the task's drop folder."""
        return UntrustedAnswer.mark(self._service.save_attachments(task, folder, uid, indexes))

    def register(self, mcp: MCPServer, boundary: ToolBoundary) -> None:
        """Expose both tools on `mcp`, each through `boundary`."""
        mcp.tool(
            name="list_attachments",
            description=(
                "List every attachment of one message: plain attachments, inline images, messages "
                "forwarded as attachments (listed as .eml, then their own attachments) and the "
                "files inside an Outlook winmail.dat. Gives index, filename, content_type, size, "
                "inline and origin; never the content. Does not mark the message as read. "
                + UNTRUSTED
            ),
            annotations=_READ,
        )(boundary.wrap(self.list_attachments))
        mcp.tool(
            name="save_attachments",
            description=(
                "Save attachments of one message into your task's drop folder, in a sub-folder "
                "named '<date> - <subject> - uid<uid>'. indexes (from list_attachments) picks "
                "some; omitted, all are saved. Never overwrites: a content already in the message "
                "folder (whatever its name) is reported as already_saved, a name taken by another "
                "file gets ' (2)'. The duplicate search is bounded and best-effort: when the "
                "folder holds more files than it reads, the file is saved anyway with "
                "dedup='partial' (it may then be a second copy); otherwise dedup='complete'. Files "
                "over the size limit are reported as too_large. Returns each file's local_path, "
                "relative_path, draft_path (to attach it with create_draft), size, sha256 and "
                "dedup. Copy the files you "
                "keep elsewhere yourself (cp -n): task folders are purged. " + TASK + UNTRUSTED
            ),
            annotations=_WRITE,
        )(boundary.wrap(self.save_attachments))
