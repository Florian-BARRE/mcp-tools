# ====== Code Summary ======
# Behaviour of RefusalCategory, CommonCategory and Refusal: value, fixed label, public sentence.

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import CommonCategory, Refusal, RefusalCategory


class _NoteCategory(RefusalCategory):
    NOTE_EMPTY = ("note_empty", "a note needs some text")


def test_member_carries_value_and_label():
    assert _NoteCategory.NOTE_EMPTY.value == "note_empty"
    assert _NoteCategory.NOTE_EMPTY == "note_empty"
    assert _NoteCategory.NOTE_EMPTY.label == "a note needs some text"
    assert _NoteCategory("note_empty") is _NoteCategory.NOTE_EMPTY


def test_public_text_is_value_and_label_only():
    refusal = Refusal(CommonCategory.NOT_FOUND)
    assert refusal.public_text() == "not_found: no such file in your task folder"
    assert str(refusal) == "not_found"


@pytest.mark.parametrize("category", list(CommonCategory))
def test_every_common_label_is_a_fixed_sentence(category):
    assert category.label and "/" not in category.label.replace("'/'", "")
    assert category.value == category.value.lower()
