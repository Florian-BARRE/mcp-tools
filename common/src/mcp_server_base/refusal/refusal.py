# ====== Code Summary ======
# Refusal: the one expected error of every tool. It carries a public category and nothing else: no
# exception text, no provider message, no path, no secret. The detail of a failure goes to the log
# only.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Local Project Imports ======
from .refusal_category import RefusalCategory


class Refusal(Exception):
    """An expected failure, shown to the client as its category and fixed label.

    Args:
        category (RefusalCategory): The public reason.
    """

    category: RefusalCategory

    def __init__(self, category: RefusalCategory) -> None:
        super().__init__(category.value)
        self.category = category

    # =======================
    #   Public Methods
    # =======================
    def public_text(self) -> str:
        """Return the one sentence the client sees.

        Returns:
            str: `"<value>: <label>"`.
        """
        return f"{self.category.value}: {self.category.label}"
