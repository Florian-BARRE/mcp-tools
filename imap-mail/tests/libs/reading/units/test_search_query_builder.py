# ====== Code Summary ======
# SearchQueryBuilder and ListBounds: checked criteria and paging; control characters, bad dates,
# a header value without a name, out-of-range limits and offsets are refused by category.

# ====== Standard Library Imports ======
from datetime import date

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.reading import ListBounds, ReadingCategory, SearchQueryBuilder
from mcp_server_base import Refusal


def test_a_query():
    query = SearchQueryBuilder().build(sender="a", since="2026-11-01", flagged=False, text="")
    assert (query.sender, query.since, query.flagged, query.text) == (
        "a",
        date(2026, 11, 1),
        False,
        None,
    )
    assert SearchQueryBuilder().build().is_empty()


@pytest.mark.parametrize(
    ("arguments", "category"),
    [
        ({"subject": 'x" OR ALL\r\nA1 DELETE INBOX'}, ReadingCategory.BAD_CRITERION),
        ({"text": "x" * 201}, ReadingCategory.BAD_CRITERION),
        ({"header_name": "List Id"}, ReadingCategory.BAD_CRITERION),
        ({"header_value": "x"}, ReadingCategory.VALUE_WITHOUT_HEADER),
        ({"since": "01/11/2026"}, ReadingCategory.BAD_DATE),
    ],
)
def test_refused_queries(arguments, category):
    with pytest.raises(Refusal) as caught:
        SearchQueryBuilder().build(**arguments)
    assert caught.value.category is category


@pytest.mark.parametrize("value", [0, 101, -1, True, "5", None])
def test_limits(value):
    with pytest.raises(Refusal) as caught:
        ListBounds.limit(value, 100)
    assert caught.value.category is ReadingCategory.BAD_LIMIT


def test_offsets_and_headers():
    assert ListBounds.offset(0) == 0 and ListBounds.limit(100, 100) == 100
    for bad in (-1, 1.5, True):
        with pytest.raises(Refusal):
            ListBounds.offset(bad)
    assert ListBounds.header_names(["List-Id"]) == ("List-Id",)
    for names in (["a b"], ["x"] * 11, ["X-Bad:"]):
        with pytest.raises(Refusal):
            ListBounds.header_names(names)
