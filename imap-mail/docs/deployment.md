# Deploying imap-mail

Two ways, both from a tag `imap-mail/vX.Y.Z` (the version of `pyproject.toml`). The general guides are
[`../../docs/guides/install.md`](../../docs/guides/install.md) (uv) and
[`../../docs/guides/docker.md`](../../docs/guides/docker.md) (owners and modes of the host files); this
page gives what is particular to imap-mail.

## Task roots

One drop root and one outbox root per mailbox, each holding the marker `.mcp-task-root` so the purge may
act there. **Never** point a root at a folder that holds anything but task folders: the purge removes
stale task folders of a marked root.

## With uv (systemd)

```sh
git -C <clone> archive --format=tar imap-mail/vX.Y.Z common imap-mail | tar -x -C /opt/mcp-tools/imap-mail/src
cd /opt/mcp-tools/imap-mail/src/imap-mail
UV_PROJECT_ENVIRONMENT=/opt/mcp-tools/imap-mail/venv uv sync --locked --no-dev --no-editable
/opt/mcp-tools/imap-mail/venv/bin/imap-mail --version
```

The unit runs `/opt/mcp-tools/imap-mail/venv/bin/imap-mail serve` with a root-only `EnvironmentFile=` holding the
variables of [`settings.md`](settings.md) (the key and the IMAP password may be files: `*_FILE`) and,
when the mailbox has a signature, `IMAP_MAIL_SIGNATURE_DIR` on a folder readable by the service; a daily
timer runs `imap-mail purge --days 30` with the same file. Liveness: `imap-mail health`.

## With Docker

```sh
docker build -f imap-mail/Dockerfile --build-arg APP_GID=<task folders gid> -t imap-mail .   # from the repository root
```

The default target is the production image (`runtime`). The `smoke` target adds the in-memory sample
mailbox of `tests/support/` for `scripts/check_image.py` only: never run or publish it. The image runs as
uid 10001 and the gid of the task folders, read-only, with `IMAP_MAIL_HOST=0.0.0.0`, `IMAP_MAIL_PORT=8000`, the
roots at `/data/drop` and `/data/outbox`, and the key at `/run/secrets/mcp_token`.

### Example compose service

Secrets are files (Docker secrets, `10001:root 0400` on the host), never in the env file. Every host
path under `/example/` and the host port `18000` are example values: use the deployment's own.

```yaml
x-imap-mail: &imap-mail
  image: ghcr.io/<owner>/mcp-tools-imap-mail:0.3.3
  user: "10001:<task folders gid>"
  read_only: true
  tmpfs: [/tmp]
  environment:
    IMAP_MAIL_ALLOWED_HOSTS: "127.0.0.1,localhost"
    IMAP_MAIL_ACCOUNT_PASSWORD_FILE: /run/secrets/imap_password
    IMAP_MAIL_SIGNATURE_DIR: /data/signature
  env_file: /example/imap-mail/mailbox.env  # example path, root-only: IMAP_MAIL_ACCOUNT_HOST, _USER, FROM_ADDRESS…
  secrets:
    - source: imap_mail_mcp_token
      target: mcp_token                      # /run/secrets/mcp_token
    - source: imap_mail_imap_password
      target: imap_password                  # /run/secrets/imap_password
  security_opt: ["no-new-privileges:true"]
  cap_drop: [ALL]

services:
  imap-mail:
    <<: *imap-mail
    ports:
      - "127.0.0.1:18000:8000"               # example port, on the host's loopback only
    volumes:
      - /example/imap-mail/drop:/data/drop          # written by the server
      - /example/imap-mail/outbox:/data/outbox:ro   # the clients write, the server reads
      - /example/imap-mail/signature:/data/signature:ro
    restart: unless-stopped

  imap-mail-purge:                          # one-shot, on a host timer; never serves
    <<: *imap-mail
    profiles: [purge]
    network_mode: none
    command: ["purge", "--days", "30"]
    volumes:
      - /example/imap-mail/drop:/data/drop
      - /example/imap-mail/outbox:/data/outbox

secrets:
  imap_mail_mcp_token:
    file: /example/imap-mail/secrets/mcp-token
  imap_mail_imap_password:
    file: /example/imap-mail/secrets/imap-password
```

The container needs the IMAP server (outbound TLS, port 993 by default), whose certificate must be
trusted by the image's authorities (`ca-certificates` of the Debian base) and name
`IMAP_MAIL_ACCOUNT_HOST`; nothing else of the host is mounted. `local_path` in the answers is the path inside the container (`/data/drop/<task>/…`): clients on
the host find the same file under the host's drop root.
