# ====== Code Summary ======
# TreeSnapshot: what a purge saw of one task folder (inode and modification time of every folder and
# entry). The removal acts only on what still matches it exactly; the two errors stop a task's walk.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


class TreeLimitError(Exception):
    """A task folder holds more entries, or deeper folders, than the walk allows."""


class TreeChangedError(Exception):
    """A task folder changed (or sits on another mount) between the scan and the removal."""


@dataclass(frozen=True)
class EntryStamp:
    """One non-folder entry (file, link, FIFO…): its inode and modification time in ns."""

    ino: int
    mtime_ns: int


@dataclass
class TreeSnapshot:
    """One folder of a task tree, as scanned.

    Attributes:
        ino (int): The folder's inode.
        mtime_ns (int): The folder's modification time (changes when an entry is added, removed or
            renamed in it).
        entries (dict[str, EntryStamp]): Its non-folder entries by name.
        folders (dict[str, TreeSnapshot]): Its sub-folders by name.
        newest_ns (int): The newest modification time of the folder and everything under it.
    """

    ino: int
    mtime_ns: int
    entries: dict[str, EntryStamp] = field(default_factory=dict)
    folders: dict[str, TreeSnapshot] = field(default_factory=dict)
    newest_ns: int = 0

    def names(self) -> set[str]:
        """Every name of the folder."""
        return set(self.entries) | set(self.folders)
