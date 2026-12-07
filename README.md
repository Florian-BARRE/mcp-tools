# mcp-tools

A collection of [Model Context Protocol](https://modelcontextprotocol.io) (MCP) servers, served over
streamable HTTP behind a bearer key. Each server is a complete uv project in its own folder, built on a
shared, tested base package ([`common/`](common/README.md), Python package `mcp_server_base`).

Every server follows the same rules:

- **One key per server**: every request but the liveness probe carries `Authorization: Bearer <key>`.
- **Per-task file areas**: a tool that writes or reads a local file takes a mandatory `task` argument and
  works only inside `<drop root>/<task>/` (files the server writes) or `<outbox root>/<task>/` (files a
  client hands to the server); a `purge` command removes stale task folders.
- **Nothing sensitive in answers**: an expected failure reaches the client as a fixed category and label,
  never as an exception text, a path or a remote message.
- **Two ways to install**: with uv from a pinned tag, or as a Docker image.

## Servers

| Folder | What it serves |
|---|---|
| [`dropbox/`](dropbox/README.md) | read-only access to one Dropbox account: search, list, metadata, download into a task folder |
| `imap-mail/` | one mailbox over IMAP: reading, search, sorting, attachments saved into a task folder, HTML drafts with signature and files |
| [`server-template/`](server-template/README.md) | a minimal working server, copied to start a new one (never deployed) |
| [`common/`](common/README.md) | the shared base: HTTP app and key, settings, refusals, task folders, purge, command line |

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) 0.13 or later (it installs Python 3.15 itself), and Docker
for the images.

### With uv

```sh
git clone <repository-url> mcp-tools
cd mcp-tools/dropbox
uv sync --locked
cp .env.example .env            # fill it in; never commit it
uv run --env-file .env dropbox check
uv run --env-file .env dropbox serve
```

Every server has the same commands: `serve`, `check`, `health`, `purge --days N` and `--version`. Its
settings are listed in its `.env.example` and its `docs/`.

### With Docker

Images are built from the repository root, because they copy `common/`:

```sh
DROPBOX_APP_KEY="your-app-key"   # the Dropbox app's key (not a secret)
docker build -f dropbox/Dockerfile -t mcp-tools-dropbox .
docker run --rm --read-only --tmpfs /tmp -p 127.0.0.1:8000:8000 \
  -v "$PWD/drop:/data/drop" \
  -v "$PWD/secrets:/run/secrets:ro" \
  -e DROPBOX_APP_KEY="${DROPBOX_APP_KEY}" \
  -e DROPBOX_APP_SECRET_FILE=/run/secrets/dropbox_app_secret \
  -e DROPBOX_REFRESH_TOKEN_FILE=/run/secrets/dropbox_refresh_token \
  mcp-tools-dropbox
```

`secrets/` holds `mcp_token` (the bearer key) and the Dropbox secrets, readable by the image's user
(uid 10001); `drop/` must be writable by it.

Released images are published as `ghcr.io/<namespace>/mcp-tools-<server>:X.Y.Z`. Host preparation (owners
and modes of the mounted folders, an example Compose service): [`docs/guides/docker.md`](docs/guides/docker.md).
Installing a pinned tag with uv on a host: [`docs/guides/install.md`](docs/guides/install.md).

## Development

```sh
uv run --no-project scripts/check_project.py --all          # every project: lock, format, lint, tests
uv run --no-project --with pytest==9.2.0 pytest tests -q     # repository guards and scripts' tests
uv run --no-project scripts/check_image.py server-template   # image smoke test (Docker)
```

- Contributing, adding a server, releasing: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Architecture and design records: [`docs/README.md`](docs/README.md)
- Reporting a vulnerability: [`SECURITY.md`](SECURITY.md)

## License

[MIT](LICENSE).
