# ====== Code Summary ======
# Starts a new server: copies server-template to <name>, renaming its package, variables, classes.
#
# Usage: uv run --no-project scripts/new_server.py <name>      (lower-case words joined by '-')
# Then: docs/guides/new-server.md (uv lock, README, docs, first tools).
# Exit codes: 0 created, 2 invalid or existing name.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import Narrator, Repository, ServerCopier


def main(argv: list[str] | None = None) -> int:
    """Create the server folder; returns the exit code."""
    parser = argparse.ArgumentParser(description="Create a new server from server-template.")
    parser.add_argument("name", help="the folder and command name, e.g. calendar-files")
    args = parser.parse_args(argv)
    narrator = Narrator("new_server")
    copier = ServerCopier(Repository(Path(__file__).resolve().parents[1]))
    try:
        target = copier.copy(args.name)
    except ValueError as err:
        narrator.error(str(err))
        return 2
    narrator.info(
        f"created {target.name}/: now run `uv lock` in it, then docs/guides/new-server.md"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
