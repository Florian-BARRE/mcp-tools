# ====== Code Summary ======
# ReplyQuote: the original is introduced in French with its date and sender, quoted as escaped
# HTML and as « > » lines, and bounded.

# ====== Standard Library Imports ======
from datetime import datetime

# ====== Third-Party Library Imports ======
from imap_mail.libs.drafts import ReplyQuote
from imap_mail.libs.drafts.reply_quote import MAX_QUOTED_CHARS
from imap_mail.libs.mailbox_access import RawMessage
from support.builders import SampleMessages


def _raw(body: bytes) -> RawMessage:
    return RawMessage(
        uid="7",
        folder="INBOX",
        raw=body,
        subject="CR",
        sender="Sandy <sandy@example.com>",
        date=datetime(2026, 11, 20, 10, 5),
    )


def test_the_original_is_quoted():
    quote = ReplyQuote().quote(_raw(SampleMessages.with_file("a.txt", b"x", subject="CR")))
    assert quote.text.startswith("Le 20/11/2026 à 10:05, Sandy <sandy@example.com> a écrit :\n> ")
    assert "&lt;sandy@example.com&gt;" in quote.html and "border-left:3px" in quote.html


def test_markup_in_the_original_stays_text_and_is_bounded():
    raw = (
        b"From: a@example.com\r\nSubject: x\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
        + b"<script>x</script>"
        + b"y" * (MAX_QUOTED_CHARS + 50)
    )
    quote = ReplyQuote().quote(_raw(raw))
    assert "<script>" not in quote.html and "[…]" in quote.text
    assert len(quote.text) < MAX_QUOTED_CHARS + 200
