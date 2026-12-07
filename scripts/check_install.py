# ====== Code Summary ======
# Proves a server installs the way a production host installs it: archive of common/ and the
# server at a ref, `uv sync --locked --no-dev --no-editable` from that archive alone, then
# `<server> --version`.
#
# Usage: uv run --no-project scripts/check_install.py <server> [--ref <commit|tag>] (default HEAD)
# Exit codes: 0 installed and ran, 1 failed, 2 usage error.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import CommandRunner, InstallChecker, Narrator, Repository


def main(argv: list[str] | None = None) -> int:
    """Install the server from an archive; returns the exit code."""
    repository = Repository(Path(__file__).resolve().parents[1])
    parser = argparse.ArgumentParser(description="Install a server from an archive.")
    parser.add_argument("server", choices=repository.servers())
    parser.add_argument("--ref", default="HEAD", help="commit, branch or tag (default HEAD)")
    args = parser.parse_args(argv)
    narrator = Narrator("check_install")
    checker = InstallChecker(repository, CommandRunner(narrator), narrator, dict(os.environ))
    return 0 if checker.check(args.server, args.ref) else 1


if __name__ == "__main__":
    sys.exit(main())
