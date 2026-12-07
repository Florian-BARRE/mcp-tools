# ====== Code Summary ======
# On a server tag `<server>/vX.Y.Z`: checks the tag against the server's version, builds the image
# and pushes it as `<registry>/mcp-tools-<server>:X.Y.Z` (the caller is logged in to the registry).
#
# Usage: uv run --no-project scripts/publish_image.py <tag> --registry ghcr.io/<namespace>
# Exit codes: 0 published, 1 failed, 2 usage error or a tag that does not match.

# ====== Standard Library Imports ======
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# ====== Local Project Imports ======
from repo_tools import CommandRunner, ImagePublisher, Narrator, Repository


def main(argv: list[str] | None = None) -> int:
    """Publish the image of a tag; returns the exit code."""
    parser = argparse.ArgumentParser(description="Publish the image of a server tag.")
    parser.add_argument("tag", help="<server>/vX.Y.Z")
    parser.add_argument("--registry", required=True, help="image prefix, e.g. ghcr.io/<namespace>")
    args = parser.parse_args(argv)
    narrator = Narrator("publish_image")
    repository = Repository(Path(__file__).resolve().parents[1])
    publisher = ImagePublisher(repository, CommandRunner(narrator), narrator, args.registry.lower())
    try:
        publisher.parse(args.tag)
    except ValueError as err:
        narrator.error(str(err))
        return 2
    return 0 if publisher.publish(args.tag) else 1


if __name__ == "__main__":
    sys.exit(main())
