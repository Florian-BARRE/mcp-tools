# ====== Code Summary ======
# RenderedBody: one piece of a draft rendered twice from the same source: an HTML fragment
# (escaped, inline styles) and its clean plain-text twin.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RenderedBody:
    """An HTML fragment and its text.

    Attributes:
        html (str): The HTML fragment (no document around it).
        text (str): The same content as plain text.
    """

    html: str
    text: str
