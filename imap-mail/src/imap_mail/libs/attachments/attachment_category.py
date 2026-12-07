# ====== Code Summary ======
# AttachmentCategory: the refusal reasons of the attachment tools, added to the shared ones.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class AttachmentCategory(RefusalCategory):
    """Why an attachment call was refused, as the client sees it."""

    NO_ATTACHMENT = ("no_attachment", "this message has no attachment")
    UNKNOWN_INDEX = (
        "unknown_index",
        "an index is not one of this message's attachments: list_attachments gives them",
    )
    NO_FREE_NAME = (
        "no_free_name",
        "too many files already have this name in the message's folder",
    )
