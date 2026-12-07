# ====== Code Summary ======
# InstallChecker: proves a server installs as a production host does: `git archive` of common/ and
# the server's folder at one commit or tag, extracted alone, then `uv sync --locked --no-dev
# --no-editable` into a fresh environment, and the installed command answers `--version`.

# ====== Standard Library Imports ======
from __future__ import annotations

import tarfile
import tempfile
from collections.abc import Mapping
from pathlib import Path

# ====== Local Project Imports ======
from .command_runner import CommandRunner
from .narrator import Narrator
from .repository import COMMON, Repository


class InstallChecker:
    """Install a server from an archive of the repository.

    Args:
        repository (Repository): The checkout.
        runner (CommandRunner): Runs the commands.
        narrator (Narrator): The script's log.
        base_env (Mapping[str, str]): The environment uv runs in (the entry point's).
    """

    _repository: Repository
    _runner: CommandRunner
    _narrator: Narrator
    _base_env: Mapping[str, str]

    def __init__(
        self,
        repository: Repository,
        runner: CommandRunner,
        narrator: Narrator,
        base_env: Mapping[str, str],
    ) -> None:
        self._repository = repository
        self._runner = runner
        self._narrator = narrator
        self._base_env = base_env

    def check(self, server: str, ref: str) -> bool:
        """Install `server` as it is at `ref` and run it.

        Args:
            server (str): A server project.
            ref (str): A commit, a branch or a tag (`<server>/vX.Y.Z`).

        Returns:
            bool: True when the archive installs from its lock and the command runs.

        Raises:
            ValueError: If `server` is not a server of the repository.
        """
        if server not in self._repository.servers():
            raise ValueError(f"not a server of this repository: {server}")
        with tempfile.TemporaryDirectory(prefix="mcp-install-") as raw_work:
            work = Path(raw_work)
            archive = work / "source.tar"
            # 1. The two folders at `ref`, nothing else of the repository.
            command = ["git", "archive", "--format=tar", "-o", str(archive), ref, COMMON, server]
            if not self._runner.run(command, cwd=self._repository.root):
                return False
            source = work / "source"
            with tarfile.open(archive) as tar:
                tar.extractall(source, filter="data")
            # 2. The environment from the exact lock, common copied in (not linked to the archive).
            env = dict(self._base_env, UV_PROJECT_ENVIRONMENT=str(work / "venv"))
            sync = ["uv", "sync", "--locked", "--no-dev", "--no-editable"]
            if not self._runner.run(sync, cwd=source / server, env=env):
                return False
            # 3. The installed command runs from the environment alone.
            ok = self._runner.run([str(work / "venv" / "bin" / server), "--version"], cwd=work)
        self._narrator.info(f"install of {server} at {ref}: {'ok' if ok else 'failed'}")
        return ok
