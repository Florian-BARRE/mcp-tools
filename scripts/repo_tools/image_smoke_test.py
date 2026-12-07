# ====== Code Summary ======
# ImageSmokeTest: builds a server's image and runs it the way docs/guides/docker.md tells an
# operator to: as the server's fixed uid and the clients' group, read-only root, the drop root owned
# by the server (2750), the outbox owned by the clients (2770), the key as a 0400 file of the
# server's uid, the port on the loopback. It checks the liveness probe without a key, a call refused
# without the key and served with it, the HEALTHCHECK command, that the clients' group cannot read
# the key, the server's real calls (`docker/smoke_calls.json`: a write the clients then read, a read
# of the outbox), and a one-shot purge with both roots mounted read-write that removes a stale task
# (in the outbox, or in the drop root for a server without outbox). A Dockerfile with a `smoke`
# stage is built at that stage (test doubles added); the production stage stays the default. The
# containers are removed by their exact names, the workspace by its exact paths.

# ====== Standard Library Imports ======
from __future__ import annotations

import json
import secrets
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

# ====== Local Project Imports ======
from .command_runner import CommandRunner
from .narrator import Narrator
from .repository import Repository
from .server_image_layout import ServerImageLayout
from .smoke_calls import SmokeCalls
from .smoke_workspace import SmokeWorkspace

# ====== Constants ======
SERVER_UID: Final[int] = 10001
CONTAINER_PORT: Final[int] = 8000
START_TIMEOUT_SECONDS: Final[float] = 60.0
HTTP_TIMEOUT_SECONDS: Final[float] = 5.0
PURGE_TIMEOUT_SECONDS: Final[int] = 120
SMOKE_ENV: Final[str] = "docker/smoke.env"
_LIST_TOOLS: Final[bytes] = json.dumps(
    {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
).encode()


class ImageSmokeTest:
    """Build and probe a server's image.

    Args:
        repository (Repository): The checkout.
        runner (CommandRunner): Runs docker.
        narrator (Narrator): The script's log.
        gid (int): The clients' gid (the host user's group, so the test reads what the server
            writes, as a client would).
    """

    def __init__(
        self, repository: Repository, runner: CommandRunner, narrator: Narrator, gid: int
    ) -> None:
        self._repository = repository
        self._runner = runner
        self._narrator = narrator
        self._gid = gid

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _status(url: str, key: str | None = None) -> int:
        """The HTTP status of a probe (GET), or of a tools/list call (POST) when `key` is given."""
        headers = {
            "accept": "application/json, text/event-stream",
            "content-type": "application/json",
        }
        data = None
        if key is not None:
            data = _LIST_TOOLS
            if key:
                headers["authorization"] = f"Bearer {key}"
        request = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:  # noqa: S310
                return response.status
        except urllib.error.HTTPError as err:
            return err.code
        except urllib.error.URLError, OSError:
            return 0

    def _wait_alive(self, base: str) -> bool:
        """Poll the liveness probe until it answers 200, within the start timeout."""
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if self._status(f"{base}/api/health") == 200:
                return True
            time.sleep(1)
        self._narrator.error("the container did not answer its liveness probe in time")
        return False

    def _mounts(self, space: SmokeWorkspace, outbox_suffix: str) -> list[str]:
        """The run options of the documented identity and mounts (the outbox `:ro` or not)."""
        return [
            "--user", f"{SERVER_UID}:{self._gid}", "--read-only", "--tmpfs", "/tmp",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "-v", f"{space.drop}:/data/drop", "-v", f"{space.outbox}:/data/outbox{outbox_suffix}",
            "-v", f"{space.key_file}:/run/secrets/mcp_token:ro",
        ]  # fmt: skip

    def _real_calls(self, base: str, key: str, calls: SmokeCalls, space: SmokeWorkspace) -> bool:
        """Run the server's real calls; then read what it wrote, as a client."""
        passed = True
        for call in calls.calls:
            text = SmokeCalls.call(base, key, call["tool"], call["arguments"])
            ok = text is not None and call["result_contains"] in text
            self._narrator.info(f"call {call['tool']}: {'ok' if ok else 'FAILED'}")
            passed = passed and ok
        for relative, expected in calls.drop_files.items():
            ok = space.drop_text(relative) == expected
            self._narrator.info(f"clients read a written file: {'ok' if ok else 'FAILED'}")
            passed = passed and ok
        return passed

    def _probe(
        self, container: str, base: str, key: str, server: str, space: SmokeWorkspace
    ) -> bool:
        """The checks on the running container."""
        checks = {
            "liveness without key": self._status(f"{base}/api/health") == 200,
            "call without key refused": self._status(f"{base}/mcp", key="") == 401,
            "call with key served": self._status(f"{base}/mcp", key=key) == 200,
            "HEALTHCHECK command": self._runner.run(
                ["docker", "exec", container, server, "health"], cwd=self._repository.root
            ),
            "key unreadable by the clients": space.key_hidden_from_clients(),
        }
        for name, passed in checks.items():
            self._narrator.info(f"{name}: {'ok' if passed else 'FAILED'}")
        return all(checks.values())

    def _purge(self, tag: str, name: str, space: SmokeWorkspace, extra: list[str]) -> bool:
        """The one-shot purge service: both roots read-write; the stale task must go."""
        ran = self._runner.run(
            ["docker", "run", "--rm", "--name", name, "--network", "none",
             *self._mounts(space, ""), *extra, tag, "purge", "--days", "1"],
            cwd=self._repository.root,
            timeout=PURGE_TIMEOUT_SECONDS,
        )  # fmt: skip
        ok = ran and space.stale_task_removed()
        self._narrator.info(f"purge with read-write roots: {'ok' if ok else 'FAILED'}")
        return ok

    def _serve_and_probe(
        self, server: str, tag: str, space: SmokeWorkspace, key: str, calls: SmokeCalls
    ) -> bool:
        """Run the server container, probe it, then the purge one-shot; remove the containers."""
        root = self._repository.root
        container = f"mcp-smoke-{server}-{self._narrator.run_id}"
        extra: list[str] = []
        smoke_env = root / server / SMOKE_ENV
        if smoke_env.is_file():
            extra = ["--env-file", str(smoke_env)]
        run = ["docker", "run", "-d", "--name", container, "-p", f"127.0.0.1::{CONTAINER_PORT}"]
        try:
            if not self._runner.run([*run, *self._mounts(space, ":ro"), *extra, tag], cwd=root):
                return False
            port = self._runner.output(["docker", "port", container, f"{CONTAINER_PORT}/tcp"], root)
            if not port:
                return False
            base = f"http://127.0.0.1:{port.strip().splitlines()[0].rsplit(':', 1)[1]}"
            ok = (
                self._wait_alive(base)
                and self._probe(container, base, key, server, space)
                and self._real_calls(base, key, calls, space)
            )
            if not ok:
                self._runner.run(["docker", "logs", "--tail", "50", container], cwd=root)
        finally:
            self._runner.run(["docker", "rm", "-f", container], cwd=root)
        return ok and self._purge(tag, f"{container}-purge", space, extra)

    # =======================
    #   Public Methods
    # =======================
    def check(self, server: str) -> bool:
        """Build `server`'s image, run it, probe it, purge with it, remove it.

        Raises:
            ValueError: If `server` is not a server of the repository, or its calls file is
                malformed.
        """
        if server not in self._repository.servers():
            raise ValueError(f"not a server of this repository: {server}")
        root = self._repository.root
        calls = SmokeCalls.load(root / server)
        layout = ServerImageLayout.read(root / server)
        tag = f"mcp-tools-smoke/{server}:{self._narrator.run_id}"
        build = [
            "docker", "build", "-f", f"{server}/Dockerfile", "-t", tag, *layout.build_target(),
            "--build-arg", f"APP_UID={SERVER_UID}", "--build-arg", f"APP_GID={self._gid}", ".",
        ]  # fmt: skip
        if not self._runner.run(build, cwd=root):
            return False
        key = secrets.token_urlsafe(24)
        try:
            with tempfile.TemporaryDirectory(prefix="mcp-smoke-") as raw_work:
                space = SmokeWorkspace(
                    Path(raw_work),
                    self._runner,
                    tag,
                    SERVER_UID,
                    self._gid,
                    stale_in_drop=not layout.has_outbox,
                )
                try:
                    if not space.prepare(key, calls.outbox_files):
                        return False
                    return self._serve_and_probe(server, tag, space, key, calls)
                finally:
                    space.remove()
        finally:
            self._runner.run(["docker", "image", "rm", tag], cwd=root)
