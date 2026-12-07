# ====== Code Summary ======
# SaveStatus: what saving one attachment did (closed set, shown to the client).

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum


class SaveStatus(str, Enum):
    """What the saver did with one attachment."""

    SAVED = "saved"
    ALREADY_SAVED = "already_saved"
    TOO_LARGE = "too_large"
