# ====== Code Summary ======
# AttachmentExtractor on real messages: every attachment in order (inline images included), the
# body never listed, a forwarded message kept as .eml and opened, winmail.dat unpacked, a broken
# winmail.dat kept as it is, forwarding depth bounded.

# ====== Standard Library Imports ======
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.policy import SMTP

# ====== Third-Party Library Imports ======
from imap_mail.libs.attachments import AttachmentExtractor, TnefUnpacker
from imap_mail.libs.attachments.attachment_extractor import MAX_DEPTH
from support.builders import SampleMessages
from support.fakes import LogCapture

EXTRACTOR = AttachmentExtractor(TnefUnpacker())


def test_lists_every_attachment_in_order_with_its_type_and_content():
    parts = EXTRACTOR.extract(SampleMessages.report())
    assert [(p.index, p.filename) for p in parts] == [
        (1, "inline-1.png"),
        (2, "CR copil 20-11.pdf"),
        (3, "Budget prévisionnel.xlsx"),
    ]
    assert parts[1].content_type == "application/pdf"
    assert parts[1].payload == b"%PDF-1.7 compte rendu"
    assert parts[0].inline is True
    assert parts[1].inline is False and parts[1].origin == "message"
    assert "payload" not in parts[1].describe()


def test_the_body_text_and_html_are_not_attachments():
    assert EXTRACTOR.extract(SampleMessages.plain()) == []


def test_a_forwarded_message_is_kept_as_eml_and_its_attachments_are_listed():
    parts = EXTRACTOR.extract(SampleMessages.forwarded())
    names = [p.filename for p in parts]
    assert names[0] == "CR copil novembre.eml"
    assert parts[0].content_type == "message/rfc822"
    assert b"Subject: CR copil novembre" in parts[0].payload
    assert {"CR copil 20-11.pdf", "Budget prévisionnel.xlsx", "note.txt"} <= set(names)
    pdf = next(p for p in parts if p.filename == "CR copil 20-11.pdf")
    assert pdf.origin == "message > CR copil novembre.eml"


def test_an_outlook_winmail_dat_is_unpacked():
    parts = EXTRACTOR.extract(SampleMessages.winmail())
    assert [p.filename for p in parts] == ["devis.docx"]
    assert parts[0].payload == b"PK\x03\x04docx"
    assert parts[0].origin == "message > winmail.dat"


def test_an_unreadable_winmail_dat_is_kept_as_is_and_logged_by_type_only():
    with LogCapture() as logs:
        parts = EXTRACTOR.extract(SampleMessages.broken_winmail())
    assert [p.filename for p in parts] == ["winmail.dat"]
    assert "not tnef" not in logs.text


def test_forwarding_depth_is_bounded():
    inner = SampleMessages.with_file("deep.pdf", b"%PDF-1.7 deep")
    for level in range(MAX_DEPTH + 3):
        outer = EmailMessage()
        outer["Subject"] = f"level {level}"
        outer.set_content("x")
        outer.add_attachment(message_from_bytes(inner, policy=policy.default))
        inner = outer.as_bytes(policy=SMTP)
    parts = EXTRACTOR.extract(inner)
    assert len([p for p in parts if p.filename.endswith(".eml")]) == MAX_DEPTH + 1
    assert "deep.pdf" not in [p.filename for p in parts]
