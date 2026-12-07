# ====== Code Summary ======
# FolderContents: what MessageFolderIndex found in a message folder (content digest -> path) and
# whether its bounded search covered every candidate file. A partial search is not an error:
# deduplication is best-effort, and a second copy under a free name never overwrites anything.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FolderContents:
    """The contents already in a message folder.

    Attributes:
        paths (dict[str, str]): SHA-256 -> path relative to the task folder (first name in order).
        complete (bool): False when a bound (entries listed, files read) left candidates unread.
    """

    paths: dict[str, str] = field(default_factory=dict)
    complete: bool = True
