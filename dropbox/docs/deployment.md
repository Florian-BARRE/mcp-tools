# Deploying dropbox

Two ways, the same server: installed with uv from a pinned tag, or run as the Docker image. The general
procedures are in the repository's guides ([`install.md`](../../docs/guides/install.md),
[`docker.md`](../../docs/guides/docker.md)); this page gives what is particular to dropbox.

What the host prepares, in both cases:

- **The drop root** (e.g. `/srv/mcp-tools/dropbox/drop`): owned by the server's user and the
  clients' group, setgid (`2750` for the image's uid 10001, as the table of `docker.md`), with the marker
  `.mcp-task-root` inside so the purge may act there. dropbox reads no local file: it has no outbox.
- **The secrets**, each in a root-only file: the MCP key, the Dropbox app's secret and the account's
  refresh token (the app key is not a secret and may sit in the env file).
- **The allowed folders** the clients may read (`DROPBOX_ALLOWED_ROOTS`), chosen by the operator.

## With uv (systemd)

Install the pinned tag as `install.md` says (`git archive <tag> common dropbox`, then
`uv sync --locked --no-dev --no-editable` into `/opt/mcp-tools/dropbox/venv`), then:

```ini
# /etc/mcp-tools/dropbox.env (root, 0600)
DROPBOX_PORT=8211
DROPBOX_DROP_ROOT=/srv/mcp-tools/dropbox/drop
DROPBOX_MCP_TOKEN_FILE=/etc/mcp-tools/secrets/dropbox-mcp-token
DROPBOX_APP_KEY=<the app key>
DROPBOX_APP_SECRET_FILE=/etc/mcp-tools/secrets/dropbox-app-secret
DROPBOX_REFRESH_TOKEN_FILE=/etc/mcp-tools/secrets/dropbox-refresh-token
DROPBOX_ALLOWED_ROOTS=/Clients,/Projects
```

The unit runs `/opt/mcp-tools/dropbox/venv/bin/dropbox serve` with `EnvironmentFile=` that
file, `UMask=0002`, `ReadWritePaths=` the drop root and `ProtectSystem=strict`; it reaches
`api.dropboxapi.com` and `content.dropboxapi.com` over HTTPS. Check first with `dropbox check`; a
timer runs `dropbox purge --days 30` daily with the same env file.

## With Docker

```sh
docker build -f dropbox/Dockerfile --build-arg APP_GID=<clients gid> -t dropbox .   # from the repository root
```

The image (target `runtime`, the default) runs `dropbox serve` as uid 10001 and the clients' group,
read-only root, with `DROPBOX_HOST=0.0.0.0`, `DROPBOX_PORT=8000`,
`DROPBOX_DROP_ROOT=/data/drop` and `DROPBOX_MCP_TOKEN_FILE=/run/secrets/mcp_token`. Its
`HEALTHCHECK` runs `dropbox health`. No secret is in the image. The stage `smoke` is for the image
smoke test only (the server over a fake Dropbox) and is never published.

### Example compose service

An example to adapt to your host.

```yaml
x-dropbox: &dropbox
  image: ghcr.io/<namespace>/mcp-tools-dropbox:0.1.0
  user: "10001:<clients gid>"
  read_only: true                          # nothing writable but the drop root
  tmpfs: [/tmp]
  environment:
    DROPBOX_ALLOWED_HOSTS: "127.0.0.1,localhost"
    DROPBOX_ALLOWED_ROOTS: "/Clients,/Projects"
    DROPBOX_APP_KEY: "<the app key>"
    DROPBOX_APP_SECRET_FILE: /run/secrets/dropbox_app_secret
    DROPBOX_REFRESH_TOKEN_FILE: /run/secrets/dropbox_refresh_token
  secrets:
    - source: dropbox_mcp_token
      target: mcp_token                    # /run/secrets/mcp_token (10001:root 0400 on the host)
    - source: dropbox_app_secret
      target: dropbox_app_secret
    - source: dropbox_refresh_token
      target: dropbox_refresh_token
  security_opt: ["no-new-privileges:true"]
  cap_drop: [ALL]

services:
  dropbox:
    <<: *dropbox
    ports:
      - "127.0.0.1:8211:8000"              # only on the host's loopback, behind the MCP gateway
    volumes:
      - /srv/mcp-tools/dropbox/drop:/data/drop
    restart: unless-stopped

  dropbox-purge:                     # one-shot, on a host timer; never serves
    <<: *dropbox
    profiles: [purge]
    network_mode: none
    command: ["purge", "--days", "30"]
    volumes:
      - /srv/mcp-tools/dropbox/drop:/data/drop

secrets:
  dropbox_mcp_token:
    file: /etc/mcp-tools/secrets/dropbox-mcp-token          # 10001:root 0400, never committed
  dropbox_app_secret:
    file: /etc/mcp-tools/secrets/dropbox-app-secret         # 10001:root 0400
  dropbox_refresh_token:
    file: /etc/mcp-tools/secrets/dropbox-refresh-token      # 10001:root 0400
```

Run the purge with `docker compose run --rm dropbox-purge` from a host timer (exit 1 when a task or
the root could not be handled; the report gives counts only). The purge reads the same settings, so it
needs the secrets too, but it never calls Dropbox.
