# Running a server as a Docker image

Each server has a `Dockerfile`, built from the repository root (it copies `common/`):

```sh
docker build -f <server>/Dockerfile --build-arg APP_UID=<uid> --build-arg APP_GID=<clients gid> -t <server> .
```

- Stages: `build` (uv, `uv sync --locked --no-dev --no-editable`, bytecode compiled) → `runtime` (Python slim
  pinned by digest, the environment only, user `APP_UID:APP_GID`, no shell login, no home).
- Identity: the server runs as its own fixed uid (`APP_UID`, 10001 by default: no client user has it)
  and the clients' group as gid (`APP_GID`, or `user: "10001:<clients gid>"` at run time). A published image
  uses 10001:10001.
- The image sets `<PREFIX>HOST=0.0.0.0`, `<PREFIX>PORT=8000`, `<PREFIX>DROP_ROOT=/data/drop`,
  `<PREFIX>OUTBOX_ROOT=/data/outbox`, `<PREFIX>MCP_TOKEN_FILE=/run/secrets/mcp_token`. No secret is in the
  image: the key comes from a file mounted at run time.
- `HEALTHCHECK` runs `<server> health` (the liveness probe on the loopback).
- `scripts/check_image.py <server>` builds the image and smoke-tests it exactly as below (CI does it for
  every changed server): uid 10001, the modes of the table, the server's real calls
  (`<server>/docker/smoke_calls.json`: a write the clients' group then reads, a read of the outbox), and
  the purge one-shot that must remove a stale task (laid in the outbox, or in the drop root for a server
  without outbox). A Dockerfile with a `smoke` stage (test doubles added, never published) is built at
  that stage; the published image is the last stage, `runtime` (`new-server.md`, step 7).

## Host files: owners and modes

Compose bind-mounts files and folders with their host owner and mode, so they are set on the host.

| Path (host) | Owner | Mode | Why |
| --- | --- | --- | --- |
| key file (`.../mcp-token`) | `10001:root` | `0400` | only the server's uid reads it; never the clients' group |
| drop root | `10001:<clients gid>` | `2750` | only the server writes; the clients read (setgid: new folders keep the group) |
| outbox root | `<client uid>:<clients gid>` | `2770` | the clients write; the server's group reads, and the purge may remove |
| marker `.mcp-task-root` in each root | owner of the root | `0644` | the purge acts only on a marked root |

```sh
install -o 10001 -g root -m 0400 /dev/stdin /etc/mcp-tools/secrets/imap-mail-mcp-token   # paste the key
install -d -o 10001 -g <clients gid> -m 2750 /srv/mcp-tools/imap-mail/drop
install -d -o <client uid> -g <clients gid> -m 2770 /srv/mcp-tools/imap-mail/outbox
install -m 0644 /dev/null /srv/mcp-tools/imap-mail/drop/.mcp-task-root     # the purge acts only here
install -m 0644 /dev/null /srv/mcp-tools/imap-mail/outbox/.mcp-task-root
```

The clients write in the outbox with `umask 0002`, so the folders they make stay writable by the group
and the purge can remove them; a folder it cannot remove is counted as failed and left, never forced.
The server reads a file of the outbox only when it is a regular file with a single link, on the
root's own mount (no symlink, hard link or mount under a root); the drop root is written by the server
alone. Keep `fs.protected_hardlinks=1` (the Linux default) on the host.

## Example compose service

An example to adapt to your host.

```yaml
x-imap-mail: &imap-mail
  image: ghcr.io/<namespace>/mcp-tools-imap-mail:1.0.0
  user: "10001:<clients gid>"
  read_only: true                         # nothing writable but the mounts
  tmpfs: [/tmp]
  environment:
    IMAP_MAIL_ALLOWED_HOSTS: "127.0.0.1,localhost"
  env_file: /etc/mcp-tools/imap-mail.env     # root-only: the server's own settings (no key here)
  secrets:
    - source: imap_mail_mcp_token
      target: mcp_token                   # read as /run/secrets/mcp_token (10001, 0400 on the host)
  security_opt: ["no-new-privileges:true"]
  cap_drop: [ALL]

services:
  imap-mail:
    <<: *imap-mail
    ports:
      - "127.0.0.1:8211:8000"             # only on the host's loopback, behind the MCP gateway
    volumes:
      - /srv/mcp-tools/imap-mail/drop:/data/drop              # the drop root, written by the server
      - /srv/mcp-tools/imap-mail/outbox:/data/outbox:ro       # the outbox root: the server only reads
    restart: unless-stopped

  imap-mail-purge:                        # one-shot, on a host timer; never serves
    <<: *imap-mail
    profiles: [purge]
    network_mode: none
    command: ["purge", "--days", "30"]
    volumes:
      - /srv/mcp-tools/imap-mail/drop:/data/drop              # read-write: the purge removes
      - /srv/mcp-tools/imap-mail/outbox:/data/outbox          # read-write: the purge removes

secrets:
  imap_mail_mcp_token:
    file: /etc/mcp-tools/secrets/imap-mail-mcp-token     # 10001:root 0400, never committed
```

The purge has its own service because it removes from both roots, which the serving container mounts
read-only (the outbox) or must not lose (a purge is not a request): run it with
`docker compose run --rm imap-mail-purge` from a host timer. It exits 1 when a task or a root could
not be handled (the report line says how many, never which).
