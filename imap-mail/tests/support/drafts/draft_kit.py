# ====== Code Summary ======
# DraftKit: builds a DraftWriter on a sample mailbox and real task folders under a test's
# temporary folder, with a neutral example signature (never a real one), so each draft test
# changes one thing at a time.

# ====== Standard Library Imports ======
from __future__ import annotations

from pathlib import Path
from typing import Final

# ====== Third-Party Library Imports ======
from imap_mail.libs.addresses import SenderIdentities
from imap_mail.libs.drafts import (
    DraftFileReader,
    DraftLayout,
    DraftLimits,
    DraftRenderer,
    DraftStyle,
    DraftWriter,
    LightMarkupRenderer,
    ReplyQuote,
    Signature,
    SignatureBuilder,
)

# ====== Local Project Imports ======
from ..builders import SampleMessages
from ..sample import SampleFolder, SampleMailbox, SampleMessage

# ====== Constants ======
PNG: Final[bytes] = b"\x89PNG\r\n\x1a\nimage"
SIGNATURE_HTML: Final[str] = (
    "<p><b>Prénom Nom</b><br>Exemple SAS</p>"
    '<img src="cid:logo.png" width="120" height="40" alt="logo">'
)


class DraftKit:
    """A writer, its mailbox and its task folders.

    Args:
        base (Path): A temporary folder.
        with_signature (bool): Give the mailbox the example signature.
        max_message_bytes (int): The largest draft written.
        limits (DraftLimits | None): The bounds of a draft's files.
    """

    def __init__(
        self,
        base: Path,
        with_signature: bool = True,
        max_message_bytes: int = 4_000_000,
        limits: DraftLimits | None = None,
    ) -> None:
        self.outbox, self.drop = base / "outbox", base / "drop"
        (self.outbox / "t1").mkdir(parents=True)
        (self.drop / "t1" / "m").mkdir(parents=True)
        (self.outbox / "t1" / "schema-1.png").write_bytes(PNG)
        (self.drop / "t1" / "m" / "Devis.pdf").write_bytes(b"%PDF-1.7 devis")
        self.mailbox = SampleMailbox(
            {
                "INBOX": SampleFolder(
                    messages={
                        "7": SampleMessage(SampleMessages.report(), seen=True),
                        "8": SampleMessage(SampleMessages.plain(), seen=True),
                    }
                ),
                "Brouillons": SampleFolder(flags=frozenset({"\\drafts"})),
            }
        )
        reader = DraftFileReader(
            self.outbox, self.drop, limits or DraftLimits(1_000_000, 2_000_000, 10)
        )
        signature = self.signature() if with_signature else None
        renderer = DraftRenderer(
            LightMarkupRenderer(), DraftLayout(DraftStyle()), ReplyQuote(), signature
        )
        self.writer = DraftWriter(
            self.mailbox,
            SenderIdentities("Owner <owner@example.com>", ("Alias <alias@example.com>",)),
            None,
            reader,
            renderer,
            max_message_bytes,
        )

    @staticmethod
    def signature() -> Signature:
        """The neutral example signature, with its logo."""
        return SignatureBuilder().build(SIGNATURE_HTML, None, [("logo.png", PNG)])

    def drafts(self) -> dict[str, SampleMessage]:
        """The drafts written so far."""
        return self.mailbox.folders["Brouillons"].messages
