# ====== Code Summary ======
# RefusalCategory: the base of every closed set of public refusal reasons. Each member carries its
# value (what a program matches on) and its fixed label (the one sentence a client reads), declared
# together.

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum


class RefusalCategory(str, Enum):
    """Base of the public refusal reasons of a server; it declares no member itself.

    A subclass declares each member as a pair `NAME = ("value", "fixed label")`. The label is
    written once, in English, and never carries a path, a remote text or a secret.

    Examples:
        >>> class NoteCategory(RefusalCategory):
        ...     NOTE_EMPTY = ("note_empty", "a note needs some text")
        >>> NoteCategory.NOTE_EMPTY.label
        'a note needs some text'
    """

    label: str

    def __new__(cls, value: str, label: str) -> RefusalCategory:
        member = str.__new__(cls, value)
        member._value_ = value
        member.label = label
        return member
