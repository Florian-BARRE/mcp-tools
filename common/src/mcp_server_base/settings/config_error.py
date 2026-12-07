# ====== Code Summary ======
# ConfigError: the settings are missing or unusable. Its message lists every problem at once, each
# by the variable's name and a fixed reason, never by its value (a secret must not reach a startup
# error).

# ====== Standard Library Imports ======
from __future__ import annotations


class ConfigError(Exception):
    """The settings cannot be used; the server must not start.

    Args:
        problems (list[str]): One fixed sentence per problem, naming the variable, never its value.
    """

    problems: list[str]

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = list(problems)
