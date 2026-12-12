# ====== Code Summary ======
# ImapCopyExpunge: the move of a server that has no MOVE but announces UIDPLUS (RFC 4315), such
# as OVH. Three steps, each proved before the next: UID COPY (the server's COPYUID must map every
# uid: else the originals are not touched), UID STORE \Deleted, then UID EXPUNGE of those uids
# only (never a plain EXPUNGE, which would also remove other messages already flagged \Deleted).
# A failure after the copy puts the \Deleted flags back and raises MOVE_NOT_CONFIRMED: the
# originals stay, nothing is lost.

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Any, Final

# ====== Third-Party Library Imports ======
from imap_tools.errors import MailboxCopyError, MailboxDeleteError
from imap_tools.utils import check_command_status
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from .imap_copy_uid import ImapCopyUid
from .mailbox_category import MailboxCategory

# ====== Constants ======
_DELETED: Final[str] = "(\\Deleted)"


class ImapCopyExpunge:
    """Move uids of the selected folder by COPY then UID EXPUNGE.

    Args:
        client (Any): The imaplib connection, a folder selected read-write.
    """

    _client: Any

    def __init__(self, client: Any) -> None:
        self._client = client

    # =======================
    #   Public Methods
    # =======================
    def run(self, uids: list[str], encoded_target: str) -> dict[str, str]:
        """Copy `uids` into `encoded_target`, then remove exactly those uids from the source.

        Returns:
            dict[str, str]: Source uid → new uid (COPYUID, required here).

        Raises:
            Refusal: MOVE_NOT_CONFIRMED when the copy is not proved or the originals cannot be
                removed (they stay).
        """
        selection = ",".join(uids)
        check_command_status(self._client.uid("COPY", selection, encoded_target), MailboxCopyError)
        uid_map = ImapCopyUid.parse(self._client.response("COPYUID")[1])
        if uid_map is None or set(uid_map) != set(uids):
            raise Refusal(MailboxCategory.MOVE_NOT_CONFIRMED)
        try:
            flagged = self._client.uid("STORE", selection, "+FLAGS.SILENT", _DELETED)
            check_command_status(flagged, MailboxDeleteError)
            check_command_status(self._client.uid("EXPUNGE", selection), MailboxDeleteError)
        except MailboxDeleteError, OSError, self._client.error:
            self._unflag(selection)
            raise Refusal(MailboxCategory.MOVE_NOT_CONFIRMED) from None
        return uid_map

    # =======================
    #   Private Methods
    # =======================
    def _unflag(self, selection: str) -> None:
        """Best effort: the originals stay as they were."""
        try:
            self._client.uid("STORE", selection, "-FLAGS.SILENT", _DELETED)
        except OSError, self._client.error:
            return
