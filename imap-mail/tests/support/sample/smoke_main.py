# ====== Code Summary ======
# The command of the smoke image: imap-mail exactly as `imap_mail.entrypoint.main` builds it,
# except that the mailbox is the in-memory SampleMailbox. Only the `smoke` stage of the Dockerfile
# runs it (`python -m support.sample`); the production stage never contains this package.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from imap_mail.config import RUNTIME_CONFIG, ImapMailSettings
from imap_mail.entrypoint import ImapMailProgram
from imap_mail.libs import Mailbox
from mcp_server_base import LogSetup, ServerCli

# ====== Local Project Imports ======
from .sample_mailbox import SampleMailbox


class SmokeMain:
    """Run imap-mail on the sample mailbox."""

    @staticmethod
    def _mailbox(settings: ImapMailSettings) -> Mailbox:
        return SampleMailbox.with_sample()

    def run(self, argv: list[str] | None = None) -> int:
        """Run the shared command line; returns the exit code."""
        program = ImapMailProgram(RUNTIME_CONFIG.to_dict(), mailbox_factory=self._mailbox)
        return ServerCli(program, log_setup=LogSetup()).run(argv)
