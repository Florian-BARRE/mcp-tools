# ====== Code Summary ======
# Prints, as a JSON list, the projects a change must check (every project when it touches common/,
# the scripts or the CI), for the CI matrix. --servers keeps the servers only (install, image).
# Every name is checked (lower-case words joined by '-') before it reaches the matrix: a folder with
# an invalid name fails the run.
#
# Usage: uv run --no-project scripts/changed_projects.py (--base SHA --head SHA | --all) [--servers]
# Exit codes: 0 printed, 1 git failed or an invalid project name, 2 usage error.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import COMMON, ChangeDetector, CommandRunner, Narrator, Repository


def main(argv: list[str] | None = None) -> int:
    """Print the projects to check; returns the exit code."""
    parser = argparse.ArgumentParser(description="Projects touched by a change.")
    parser.add_argument("--base", help="the commit the change starts from")
    parser.add_argument("--head", help="the commit of the change")
    parser.add_argument("--all", action="store_true", help="every project")
    parser.add_argument("--servers", action="store_true", help="leave common out")
    args = parser.parse_args(argv)
    if not args.all and not (args.base and args.head):
        parser.error("give --base and --head, or --all")
    repository = Repository(Path(__file__).resolve().parents[1])
    narrator = Narrator("changed_projects")
    try:
        projects = repository.projects()
    except ValueError as err:
        narrator.error(str(err))
        return 1
    if not args.all:
        diff = CommandRunner(narrator).output(
            ["git", "diff", "--name-only", f"{args.base}...{args.head}"], repository.root
        )
        if diff is None:
            return 1
        projects = ChangeDetector(projects).projects_to_check(diff.splitlines())
    if args.servers:
        projects = [name for name in projects if name != COMMON]
    if not all(Repository.is_project_name(name) for name in projects):
        narrator.error("an invalid project name reached the list")
        return 1
    sys.stdout.write(json.dumps(projects) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
