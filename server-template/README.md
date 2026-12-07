# server-template

A minimal mcp-tools server that uses every part of `common/` (package `mcp_server_base`): two tools,
`write_note` (into the task's drop folder) and `read_note` (from the task's outbox). It is copied to start a
new server (`scripts/new_server.py <name>`, guide `../docs/guides/new-server.md`); it is never deployed.

## Run

```sh
uv sync --locked
cp .env.example .env            # then fill it (never committed)
uv run --env-file .env server-template check
uv run --env-file .env server-template serve
```

Commands: `serve`, `check`, `health`, `purge --days N`, `--version` (exit codes: 0 done, 1 refused or failed,
2 usage). Docker: `../docs/guides/docker.md`.

## Test

```sh
uv run --no-project scripts/check_project.py server-template   # from the repository root: lock, format, lint, tests
```
