# ====== Code Summary ======
# PurgeReport: what one purge did, in counts only (no task id or path reaches a report line).

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PurgeReport:
    """The outcome of one purge, summed over every root.

    Attributes:
        removed (int): Task folders removed.
        kept (int): Task folders touched within the window, left in place.
        too_large (int): Task folders with more entries or deeper folders than the walk allows,
            left in place.
        changed (int): Task folders that changed during the purge, or hold another mount, left in
            place (a removal stopped midway leaves what was not yet checked).
        failed (int): Task folders that could not be read or removed, left in place.
        deferred (int): Task folders (or a root's listing past its bound) left because a run limit
            was reached; a later run handles them.
        ignored (int): Entries of a root that are not task folders (files, links, other names),
            never touched.
        roots_skipped (int): Roots without their marker file, or unreadable, never touched.
        roots_failed (int): Roots whose walk failed midway; the rest of the root was left.
    """

    removed: int = 0
    kept: int = 0
    too_large: int = 0
    changed: int = 0
    failed: int = 0
    deferred: int = 0
    ignored: int = 0
    roots_skipped: int = 0
    roots_failed: int = 0

    @property
    def succeeded(self) -> bool:
        """Whether every task folder and every root could be handled in this run."""
        return (self.failed, self.deferred, self.roots_skipped, self.roots_failed) == (0, 0, 0, 0)

    def describe(self) -> str:
        """The report as one `key=value` log line."""
        return (
            f"removed={self.removed}, kept={self.kept}, too_large={self.too_large}, "
            f"changed={self.changed}, failed={self.failed}, deferred={self.deferred}, "
            f"ignored={self.ignored}, roots_skipped={self.roots_skipped}, "
            f"roots_failed={self.roots_failed}"
        )
