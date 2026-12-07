# ====== Code Summary ======
# MessageUid: digits only, bounded; anything else is BAD_UID before any IMAP call.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import MailboxCategory, MessageUid
from mcp_server_base import Refusal


def test_a_uid_is_digits():
    assert MessageUid.parse("2819").value == "2819"


@pytest.mark.parametrize("raw", ["", "12a", "1:5", "-1", "12345678901", None, 7, "1 OR 2"])
def test_anything_else_is_refused(raw):
    with pytest.raises(Refusal) as caught:
        MessageUid.parse(raw)
    assert caught.value.category is MailboxCategory.BAD_UID
