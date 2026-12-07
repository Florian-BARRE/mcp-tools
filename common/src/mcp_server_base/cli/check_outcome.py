# ====== Code Summary ======
# CheckOutcome: the result of a server's own startup check (its remote dependency reachable and
# accepting the server's credentials, for example), which decides whether `serve` goes on.

# ====== Standard Library Imports ======
from __future__ import annotations

from enum import Enum


class CheckOutcome(str, Enum):
    """What the startup check found."""

    PASSED = "passed"
    # The dependency is unavailable for now: serve anyway, the tools refuse until it answers.
    DEFERRED = "deferred"
    # Something only the operator can fix (refused credentials, a bad setting): do not serve.
    FAILED = "failed"
