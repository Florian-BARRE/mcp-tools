# ====== Code Summary ======
# ImagePublisher: on a project tag `<server>/vX.Y.Z`, checks that the tag matches the server's
# version, builds its image and pushes it to the registry as `<registry>/mcp-tools-<server>:X.Y.Z`.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
import tomllib
from typing import Final

# ====== Local Project Imports ======
from .command_runner import CommandRunner
from .narrator import Narrator
from .repository import Repository

# ====== Constants ======
_TAG: Final[re.Pattern[str]] = re.compile(r"(?P<server>[a-z0-9-]+)/v(?P<version>\d+\.\d+\.\d+)")


class ImagePublisher:
    """Publish the image of a tagged server.

    Args:
        repository (Repository): The checkout, at the tag.
        runner (CommandRunner): Runs docker.
        narrator (Narrator): The script's log.
        registry (str): The image prefix (`ghcr.io/<namespace>`), lower case.
    """

    def __init__(
        self, repository: Repository, runner: CommandRunner, narrator: Narrator, registry: str
    ) -> None:
        self._repository = repository
        self._runner = runner
        self._narrator = narrator
        self._registry = registry

    def parse(self, tag: str) -> tuple[str, str]:
        """The server and the version a tag names.

        Raises:
            ValueError: If the tag is not `<server>/vX.Y.Z` of a server whose pyproject has
                that version.
        """
        match = _TAG.fullmatch(tag)
        if match is None or match["server"] not in self._repository.servers():
            raise ValueError(f"not a server tag (<server>/vX.Y.Z): {tag}")
        server, version = match["server"], match["version"]
        pyproject = self._repository.project_path(server) / "pyproject.toml"
        declared = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
        if declared != version:
            raise ValueError(f"{tag} does not match {server}'s version {declared}")
        return server, version

    def publish(self, tag: str) -> bool:
        """Build and push the image of `tag`.

        Raises:
            ValueError: See `parse`.
        """
        server, version = self.parse(tag)
        image = f"{self._registry}/mcp-tools-{server}:{version}"
        root = self._repository.root
        build = ["docker", "build", "-f", f"{server}/Dockerfile", "-t", image, "."]
        ok = self._runner.run(build, cwd=root) and self._runner.run(
            ["docker", "push", image], cwd=root
        )
        self._narrator.info(f"publish {image}: {'ok' if ok else 'failed'}")
        return ok
