# Installing a server with uv

For an operator installing a released server on a Linux host, without Docker. Nothing here runs from a
checkout of this repository except the final check.

1. **Pin**: choose the server's tag, e.g. `dropbox/v0.1.0`.
2. **Archive**: from a clone of the repository (the host itself needs no forge credential):
   `git -C <clone> fetch --tags && git -C <clone> archive --format=tar <tag> common <server>`, then
   extract the tar on the host into `/opt/mcp-tools/<server>/src/`.
3. **Install from the lock**, as root:
   `cd /opt/mcp-tools/<server>/src/<server> && UV_PROJECT_ENVIRONMENT=/opt/mcp-tools/<server>/venv uv sync --locked --no-dev --no-editable`
   then check `/opt/mcp-tools/<server>/venv/bin/<server> --version`. `--no-editable` copies common into
   the environment: the source folder may be replaced afterwards.
4. **Task roots**: create the drop root (writable by the service, setgid, group of the clients that read
   the files) and, for a server that reads files, the outbox root (writable by the clients, readable by
   the service); write the marker `.mcp-task-root` in each (`touch`), so the purge may act there. Never
   point a root at a folder that holds anything but task folders.
5. **Settings**: a root-only env file (e.g. `/etc/mcp-tools/<server>.env`) with the variables of the
   server's `.env.example`; a secret may be given as a file, `<PREFIX>MCP_TOKEN_FILE`.
6. **Service**: a hardened systemd unit `ExecStart=/opt/mcp-tools/<server>/venv/bin/<server> serve`
   (`EnvironmentFile=`, `DynamicUser=` or a fixed user, `UMask=0002`, `ReadWritePaths=` the drop root,
   `ProtectSystem=strict`); liveness: `<server> health` or `GET /api/health`.
7. **Purge**: a timer running `<server> purge --days <N>` daily with the same env file.

Before pinning a new tag, check it installs: `uv run --no-project scripts/check_install.py <server> --ref <tag>`
from a checkout of the repository.
