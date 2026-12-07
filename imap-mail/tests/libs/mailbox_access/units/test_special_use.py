# ====== Code Summary ======
# SpecialUse: a folder's role from its SPECIAL-USE flag first, then its usual name; protection
# (no rename) trusts INBOX and the flags only.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import FolderInfo, SpecialUse


def _info(name: str, *flags: str) -> FolderInfo:
    return FolderInfo(name=name, flags=frozenset(flags), delim="/")


@pytest.mark.parametrize(
    ("info", "role"),
    [
        (_info("INBOX"), SpecialUse.INBOX),
        (_info("[Gmail]/Brouillons", "\\drafts"), SpecialUse.DRAFTS),
        (_info("Corbeille"), SpecialUse.TRASH),
        (_info("Archives/Spam"), SpecialUse.JUNK),
        (_info("Clients/Acme"), None),
    ],
)
def test_roles(info, role):
    assert SpecialUse.of(info) is role


def test_protection_trusts_flags_and_inbox_only():
    assert SpecialUse.is_protected(_info("Inbox"))
    assert SpecialUse.is_protected(_info("Old", "\\noselect"))
    assert SpecialUse.is_protected(_info("X", "\\trash"))
    assert not SpecialUse.is_protected(_info("Archive"))
