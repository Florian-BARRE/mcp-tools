# Architecture

> The target the code follows, and the reference of the structure guards. Living: a change that makes it
> false updates it in the same pull request. The reasons behind it: [`decisions.md`](decisions.md).

## Repository

| Folder | Role |
|---|---|
| `common/` | the shared brick, uv project `mcp-server-base`, package `mcp_server_base` ([`../common/docs/api.md`](../common/docs/api.md)) |
| `server-template/` | a minimal working server, copied to start a new one; never deployed |
| `<server>/` | one MCP server per folder |
| `dropbox/` | read-only Dropbox server: search, list, metadata, download into the task's folder ([`../dropbox/README.md`](../dropbox/README.md)) |
| `imap-mail/` | one mailbox over IMAP: reading, search, sorting, attachments saved into a task folder, HTML drafts with signature and files ([`../imap-mail/README.md`](../imap-mail/README.md)) |
| `scripts/` | repository scripts, standard-library Python: checks, install and image tests, new server, release |
| `tests/` | repository guards (`structure/`) and the scripts' tests (`scripts/`) |
| `docs/` | repository documents (this folder) |
| `.github/workflows/` | CI (`ci.yaml`) and image release (`release.yaml`): entry points that call `scripts/` |

**A project** is a root folder holding a `pyproject.toml`: an autonomous uv project with its own
`uv.lock`, `.python-version` (3.15), `src/<package>/`, `tests/`, `docs/README.md`, `README.md`,
`CHANGELOG.md`; a server adds `.env.example` and `Dockerfile`. There is no uv workspace: a server's
dependencies move on their own. A server depends on common by path (`../common`, editable for
development); its tag and its lock carry the exact common it was tested with.

## Inside a server

```
<server>/src/<package>/
├── entrypoint.py          composition root: <Server>Program(ServerProgram) + main() → ServerCli
├── config/runtime/        RUNTIME_CONFIG(EnvConfigLoader): every variable, raw strings only
├── config/settings/       <server>_settings.py: dataclass + builder (SettingsChecker), fail-fast
├── tools/                 ToolSet classes: parse arguments → call libs → shape the answer
└── libs/                  business and adapters, one package per responsibility (python-service.md §4)
```

Layers and the direction of imports (guarded by each project's `tests/structure/imports/test_layers.py`):

```
entrypoint → config, tools, libs        tools → libs        libs → mcp_server_base only
```

`libs/` never imports `config/` (values come through constructors) nor `tools/`. Only
`config/runtime/` reads the environment (repository guard).

## Inside common

```
cli → http_app, observability, purge, settings      http_app → refusal, settings
purge → task_area, refusal                           task_area → refusal
refusal, settings, observability → nothing of the package
```

## Data

No database. Files live only in task folders: `<DROP_ROOT>/<task>/...` (written by a server) and
`<OUTBOX_ROOT>/<task>/...` (written by clients, read by a server). Roots are created by the operator
with the marker `.mcp-task-root`; `<server> purge --days N` removes stale task folders.

## Checks and CI

- `.github/workflows/ci.yaml` runs on pull requests to `main` and on `main`, with read-only permissions
  and actions pinned by full SHA. Its jobs only call `scripts/`:
  - `changes`: the projects the diff touches (all of them when `common/`, `scripts/` or `.github/`
    change, and on `main`);
  - `project` (per project): `scripts/check_project.py` = `uv lock --check`, `uv sync --locked`, ruff
    format and lint, pytest;
  - `server` (per changed server): install from an archive (`scripts/check_install.py`), then build and
    smoke-test the image (`scripts/check_image.py`);
  - `repository`: ruff on `scripts/` and `tests/`, the repository guards and the scripts' tests;
  - `ci-ok`: the one required status, green when every job above passed or had nothing to do.
- `.github/workflows/release.yaml` runs on a tag `<server>/vX.Y.Z` only: it checks the tag against the
  server's version, builds the image and pushes it.
- Guards: the repository's `tests/structure/` (required files, names and sizes, pinned builds, headers)
  and each project's `tests/structure/` (layers of imports, configuration reads).

## Delivery

- uv: a host installs a pinned tag from `git archive` of `common/` and the server, then
  `uv sync --locked --no-dev --no-editable` ([`guides/install.md`](guides/install.md)).
- Docker: one image per server, `ghcr.io/<namespace>/mcp-tools-<server>:X.Y.Z`, published on the tag
  ([`guides/docker.md`](guides/docker.md), [`guides/release.md`](guides/release.md)).
