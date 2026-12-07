# ====== Code Summary ======
# Full check of one or more projects (lock, sync, format, lint, tests), the same locally and in CI.
#
# Usage: uv run --no-project scripts/check_project.py <project> [<project> ...] | --all
# Exit codes: 0 every project passed, 1 a check failed, 2 usage error.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import CommandRunner, Narrator, ProjectChecker, Repository


def main(argv: list[str] | None = None) -> int:
    """Check the asked projects; returns the exit code."""
    repository = Repository(Path(__file__).resolve().parents[1])
    parser = argparse.ArgumentParser(description="Check mcp-tools projects.")
    parser.add_argument("projects", nargs="*", help=f"among: {', '.join(repository.projects())}")
    parser.add_argument("--all", action="store_true", help="check every project")
    args = parser.parse_args(argv)
    projects = repository.projects() if args.all else args.projects
    if not projects:
        parser.error("name a project, or --all")
    unknown = sorted(set(projects) - set(repository.projects()))
    if unknown:
        parser.error(f"not a project: {', '.join(unknown)}")
    narrator = Narrator("check_project")
    checker = ProjectChecker(repository, CommandRunner(narrator))
    failed = [project for project in projects if not checker.check(project)]
    if failed:
        narrator.error(f"failed: {', '.join(failed)}")
        return 1
    narrator.info(f"passed: {', '.join(projects)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
