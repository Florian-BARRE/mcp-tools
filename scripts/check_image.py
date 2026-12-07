# ====== Code Summary ======
# Builds a server's image and smoke-tests it under the documented identity and mounts (uid 10001,
# 0400 key file, drop 2750, outbox 2770, read-only root): liveness without key, call refused without
# key and served with it, HEALTHCHECK, key unreadable by clients, the server's real calls, purge.
#
# Usage: uv run --no-project scripts/check_image.py <server>
# Exit codes: 0 passed, 1 failed, 2 usage error.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import CommandRunner, ImageSmokeTest, Narrator, Repository


def main(argv: list[str] | None = None) -> int:
    """Build and probe the image; returns the exit code."""
    repository = Repository(Path(__file__).resolve().parents[1])
    parser = argparse.ArgumentParser(description="Build and smoke-test a server's image.")
    parser.add_argument("server", choices=repository.servers())
    args = parser.parse_args(argv)
    narrator = Narrator("check_image")
    # The container runs as the server's fixed uid; this user's group stands for the clients' group.
    smoke = ImageSmokeTest(repository, CommandRunner(narrator), narrator, os.getgid())
    return 0 if smoke.check(args.server) else 1


if __name__ == "__main__":
    sys.exit(main())
