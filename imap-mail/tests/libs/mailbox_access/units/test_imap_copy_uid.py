# ====== Code Summary ======
# ImapCopyUid: COPYUID sets are ascending whatever the range order (RFC 4315) and pair up in
# order; anything malformed or oversized gives no map rather than a wrong one.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import ImapCopyUid


def test_ranges_pair_up():
    assert ImapCopyUid.parse([b"7 3:5,8 12:10,20"]) == {"3": "10", "4": "11", "5": "12", "8": "20"}


@pytest.mark.parametrize(
    "data", [None, [], [None], [b"7 1:2 5"], [b"garbage"], [b"7 a b"], [b"7 1:99999 1:99999"]]
)
def test_no_map(data):
    assert ImapCopyUid.parse(data) is None
