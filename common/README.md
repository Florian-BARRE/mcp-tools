# mcp-server-base (`common/`)

The shared brick of every mcp-tools server (Python package `mcp_server_base`): the HTTP app behind a bearer
key, settings checks, refusals that never leak, the per-task drop area and outbox, the purge, and one
command line for every server. Its API, for a server author: [`docs/api.md`](docs/api.md).

It is never installed alone: each server depends on it by path (`../common`) and its tag carries it.

## Test

```sh
uv sync --locked
uv run ruff format --check && uv run ruff check
uv run pytest
```

or, from the repository root, `uv run --no-project scripts/check_project.py common`.
