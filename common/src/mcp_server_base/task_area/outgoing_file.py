# ====== Code Summary ======
# OutgoingFile: one file read from a task's outbox (for example a draft's attachment), with its
# bytes.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class OutgoingFile:
    """One file read from a task's outbox.

    Attributes:
        relative_path (str): The path under the task's outbox folder, as the client gave it.
        name (str): The file name.
        data (bytes): Its content.
    """

    relative_path: str
    name: str
    data: bytes = field(repr=False)
