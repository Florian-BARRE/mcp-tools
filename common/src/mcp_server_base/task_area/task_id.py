# ====== Code Summary ======
# TaskId: the client's task id, which names its own folder in every task root. Checked before
# any file access: 1 to 64 ASCII letters, digits, '_' or '-', so it can never climb out of a root or
# hide a file.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal

# ====== Constants ======
MAX_TASK_LENGTH: Final[int] = 64
_TASK: Final[re.Pattern[str]] = re.compile(rf"[A-Za-z0-9_-]{{1,{MAX_TASK_LENGTH}}}")


@dataclass(frozen=True)
class TaskId:
    """A checked task id.

    Attributes:
        value (str): The id, usable as one folder name.
    """

    value: str

    @staticmethod
    def is_valid(raw: object) -> bool:
        """Whether `raw` is a well-formed task id.

        Args:
            raw (object): Anything (a client's argument, a folder name).

        Returns:
            bool: True for 1 to 64 ASCII letters, digits, '_' or '-'.
        """
        return isinstance(raw, str) and _TASK.fullmatch(raw) is not None

    @classmethod
    def parse(cls, raw: object) -> TaskId:
        """Check a client's `task` argument.

        Args:
            raw (object): The argument as received.

        Returns:
            TaskId: The checked id.

        Raises:
            Refusal: BAD_TASK when it is not a well-formed task id.
        """
        if not cls.is_valid(raw):
            raise Refusal(CommonCategory.BAD_TASK)
        return cls(str(raw))
