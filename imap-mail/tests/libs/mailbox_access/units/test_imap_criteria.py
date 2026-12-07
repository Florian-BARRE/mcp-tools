# ====== Code Summary ======
# ImapCriteria: an empty query is ALL in US-ASCII; criteria become imap-tools' search text, in
# UTF-8 only when they need it.

# ====== Standard Library Imports ======
from datetime import date

# ====== Third-Party Library Imports ======
from imap_mail.libs.mailbox_access import ImapCriteria, SearchQuery


def test_empty_is_all():
    assert ImapCriteria.build(SearchQuery()) == ("ALL", "US-ASCII")


def test_criteria_and_charset():
    criterion, charset = ImapCriteria.build(
        SearchQuery(sender="julien", since=date(2026, 11, 1), seen=False, header=("List-Id", ""))
    )
    assert charset == "US-ASCII"
    for part in ['FROM "julien"', "SINCE 1-Nov-2026", "UNSEEN", 'HEADER "List-Id" ""']:
        assert part in criterion
    assert ImapCriteria.build(SearchQuery(subject="Sociétés"))[1] == "UTF-8"
