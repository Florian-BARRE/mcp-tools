# ====== Code Summary ======
# SampleMessages: real RFC 822 messages built with the standard library: a report with
# attachments and an inline logo, the same forwarded as an attachment, an Outlook message whose
# only attachment is a winmail.dat, a message without attachment.

# ====== Standard Library Imports ======
from __future__ import annotations

import struct
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.policy import SMTP


class SampleMessages:
    """Builders of test messages."""

    @staticmethod
    def _message(subject: str) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = "Julien <julien@example.com>"
        msg["To"] = "owner@example.com"
        msg["Subject"] = subject
        msg["Date"] = "Fri, 20 Nov 2026 10:00:00 +0100"
        msg["Message-ID"] = f"<{abs(hash(subject))}@example.com>"
        msg.set_content("Bonjour,\nci-joint le compte rendu.\n")
        return msg

    @staticmethod
    def _tnef_attribute(level: int, attr_id: int, data: bytes) -> bytes:
        checksum = sum(data) & 0xFFFF
        return struct.pack("<BII", level, attr_id, len(data)) + data + struct.pack("<H", checksum)

    @classmethod
    def report(cls) -> bytes:
        """Body text + HTML, a PDF, a spreadsheet with an accented name, an inline logo."""
        msg = cls._message("CR copil novembre")
        msg.add_alternative("<p>Bonjour, <img src='cid:logo'></p>", subtype="html")
        msg.get_payload()[1].add_related(
            b"\x89PNGlogo", maintype="image", subtype="png", cid="<logo>"
        )
        msg.add_attachment(
            b"%PDF-1.7 compte rendu",
            maintype="application",
            subtype="pdf",
            filename="CR copil 20-11.pdf",
        )
        msg.add_attachment(
            b"PK\x03\x04xlsx",
            maintype="application",
            subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="Budget prévisionnel.xlsx",
        )
        return msg.as_bytes(policy=SMTP)

    @classmethod
    def forwarded(cls) -> bytes:
        """A message forwarding the report as an attachment, plus its own note."""
        outer = cls._message("Fwd: CR copil novembre")
        outer.add_attachment(message_from_bytes(cls.report(), policy=policy.default))
        outer.add_attachment(b"note", maintype="text", subtype="plain", filename="note.txt")
        return outer.as_bytes(policy=SMTP)

    @classmethod
    def winmail(cls) -> bytes:
        """An Outlook message whose only attachment is a winmail.dat holding devis.docx."""
        tnef = struct.pack("<IH", 0x223E9F78, 0)
        tnef += cls._tnef_attribute(1, 0x00089006, struct.pack("<I", 0x00010000))
        tnef += cls._tnef_attribute(2, 0x00069002, b"\x00" * 14)
        tnef += cls._tnef_attribute(2, 0x00018010, b"devis.docx\x00")
        tnef += cls._tnef_attribute(2, 0x0006800F, b"PK\x03\x04docx")
        msg = cls._message("Devis")
        msg.add_attachment(tnef, maintype="application", subtype="ms-tnef", filename="winmail.dat")
        return msg.as_bytes(policy=SMTP)

    @classmethod
    def odd_winmail(cls) -> bytes:
        """A TNEF the parser complains about, with values from the file: a wrong checksum and a
        version of bytes 0x7e 0x51 0x2a 0x6d (logged by tnefparse as 7e512a6d)."""
        tnef = struct.pack("<IH", 0x223E9F78, 0)
        version = cls._tnef_attribute(1, 0x00089006, b"\x7e\x51\x2a\x6d")
        tnef += version[:-2] + b"\xff\xff"
        tnef += cls._tnef_attribute(2, 0x00018010, b"devis.docx\x00")
        msg = cls._message("Odd")
        msg.add_attachment(tnef, maintype="application", subtype="ms-tnef", filename="winmail.dat")
        return msg.as_bytes(policy=SMTP)

    @classmethod
    def broken_winmail(cls) -> bytes:
        """A winmail.dat that is not TNEF."""
        msg = cls._message("broken")
        msg.add_attachment(
            b"not tnef", maintype="application", subtype="ms-tnef", filename="winmail.dat"
        )
        return msg.as_bytes(policy=SMTP)

    @classmethod
    def with_file(cls, filename: str, data: bytes, subject: str = "Fichier") -> bytes:
        """A message with one attachment of the given name and content."""
        msg = cls._message(subject)
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=filename)
        return msg.as_bytes(policy=SMTP)

    @classmethod
    def plain(cls) -> bytes:
        """A message with no attachment at all."""
        return cls._message("Simple question").as_bytes(policy=SMTP)
