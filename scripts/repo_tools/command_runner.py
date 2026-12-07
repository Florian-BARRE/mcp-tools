# ====== Code Summary ======
# CommandRunner: runs one external command (uv, git, docker) with a timeout, narrated, and says
# whether it succeeded. A missing program or a timeout is a failure with its cause, never a crash.

# ====== Standard Library Imports ======
from __future__ import annotations

import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .narrator import Narrator

# ====== Constants ======
DEFAULT_TIMEOUT_SECONDS: Final[int] = 600


class CommandRunner:
    """Run commands for a script.

    Args:
        narrator (Narrator): The script's log.
    """

    _narrator: Narrator

    def __init__(self, narrator: Narrator) -> None:
        self._narrator = narrator

    def run(
        self,
        arguments: list[str],
        cwd: Path,
        env: Mapping[str, str] | None = None,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> bool:
        """Run `arguments` in `cwd`; its output goes straight to the console.

        Args:
            arguments (list[str]): The program and its arguments.
            cwd (Path): The working folder.
            env (Mapping[str, str] | None): The full environment (the current one when None).
            timeout (int): Seconds before the command is stopped.

        Returns:
            bool: True when the command exited with 0.
        """
        program = shutil.which(arguments[0])
        if program is None:
            self._narrator.error(f"{arguments[0]} is not installed")
            return False
        label = " ".join(arguments)
        self._narrator.info(f"START {label} (run_id={self._narrator.run_id})")
        try:
            completed = subprocess.run(
                [program, *arguments[1:]], cwd=cwd, env=env, timeout=timeout, check=False
            )
        except subprocess.TimeoutExpired:
            self._narrator.error(f"{label} took more than {timeout} s")
            return False
        self._narrator.info(f"END {label} (exit={completed.returncode})")
        return completed.returncode == 0

    def output(self, arguments: list[str], cwd: Path, timeout: int = 60) -> str | None:
        """Run `arguments` and return its stdout, or None when it failed."""
        program = shutil.which(arguments[0])
        if program is None:
            self._narrator.error(f"{arguments[0]} is not installed")
            return None
        try:
            completed = subprocess.run(
                [program, *arguments[1:]],
                cwd=cwd,
                timeout=timeout,
                check=False,
                capture_output=True,
                text=True,
            )
        except subprocess.TimeoutExpired:
            self._narrator.error(f"{arguments[0]} took more than {timeout} s")
            return None
        if completed.returncode != 0:
            self._narrator.error(f"{' '.join(arguments)} failed (exit={completed.returncode})")
            return None
        return completed.stdout
