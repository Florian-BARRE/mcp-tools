# ====== Code Summary ======
# DraftHeaders: addresses and threading carried; a header injection or an invalid address is
# BAD_HEADER; the Message-ID is on the sender's domain; « Re: » is added once.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import DraftCategory, DraftHeaders
from mcp_server_base import Refusal


def test_headers_and_thread():
    message = DraftHeaders().build(
        "Owner <owner@example.com>", ["a@example.com"], ["c@example.com"], [], "Sujet",
        ("<p@x>", ["<r@x>", "<p@x>"]),
    )  # fmt: skip
    assert message["In-Reply-To"] == "<p@x>" and message["References"] == "<r@x> <p@x>"
    assert str(message["Message-ID"]).endswith("@example.com>")


@pytest.mark.parametrize(
    ("to", "subject"),
    [(["a@example.com\r\nBcc: x@evil.example"], "s"), (["not an address"], "s"),
     (["a@example.com"], "s\nBcc: x@evil.example")],
)  # fmt: skip
def test_injection_is_refused(to, subject):
    with pytest.raises(Refusal) as caught:
        DraftHeaders().build("owner@example.com", to, [], [], subject, (None, []))
    assert caught.value.category is DraftCategory.BAD_HEADER


@pytest.mark.parametrize(
    ("subject", "expected"),
    [("CR", "Re: CR"), ("Re: CR", "Re: CR"), ("RE : CR", "RE : CR"), ("re:CR", "re:CR")],
)
def test_reply_subject(subject, expected):
    assert DraftHeaders.reply_subject(subject) == expected
