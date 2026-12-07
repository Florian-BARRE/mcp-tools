# mcp-tools: contributor guide

For anyone changing this repository, human or coding assistant. What the project is: [`README.md`](README.md);
how to contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Layout

- `common/`: the shared base (uv project `mcp-server-base`, package `mcp_server_base`); its API is
  [`common/docs/api.md`](common/docs/api.md).
- `<server>/`: one MCP server per folder, each an autonomous uv project (`dropbox/`, `imap-mail/`).
- `server-template/`: the minimal server copied by `scripts/new_server.py`.
- `scripts/`: repository scripts (standard-library Python): checks, install and image tests, release.
- `tests/`: repository guards (`structure/`) and the scripts' tests (`scripts/`).
- `docs/`: architecture, design decisions, guides ([`docs/README.md`](docs/README.md) is the index).

## Commands

- Install a project's dependencies: `cd <project> && uv sync --locked`
- Run a server in the foreground: `cd <server> && uv run --env-file .env <server> serve` (Ctrl-C stops it)
- Check one project (lock, format, lint, tests): `uv run --no-project scripts/check_project.py <project>`
- Repository scripts and guards:
  `uv run --no-project --with ruff==0.17.6 ruff check scripts tests` and
  `uv run --no-project --with pytest==9.2.0 pytest tests -q`
- Full check before a pull request: `uv run --no-project scripts/check_project.py --all`, then for each
  changed server `scripts/check_install.py <server>` (after a commit) and `scripts/check_image.py <server>`
  (needs Docker).

## Standards

- Commits in English, `type(scope): summary`; the scope is the project folder or `repo`.
- Commits, pull requests and their comments carry no signature or trailer line, and no personal or
  internal information (names, e-mail addresses, hosts, internal tools): describe the software only, with
  example values (`example.com`, `192.0.2.x`).
- One file, one main unit, at most 400 lines; a `====== Code Summary ======` header in every module;
  docstrings on every public element; logs through loggerplusplus (`START` / `END`), never `print`.
- Configuration is read once at the entry point: `RUNTIME_CONFIG` reads raw strings only (`env_optional`,
  no `cast=`), because configplusplus's cast errors quote the value; `SettingsChecker` checks and names
  problems without values.
- Every tool that reads or writes a local file takes `task` and goes through `TaskDropArea` /
  `TaskOutbox`; every expected failure is a `Refusal` with a fixed label (`common/docs/api.md`).
- Every behaviour change comes with its test; tests mirror the source tree
  (`tests/<path>/<units|integration>/test_<subject>.py`); never skip or weaken a test or a guard.
- Repository scripts are standard-library Python (they run before any sync) and log through their
  `Narrator`, not loggerplusplus: a documented exception.

## Points of care

- A change to `common/` is a change to every server: CI checks them all; bump common's version and run
  `uv lock` in each server when its API or dependencies change.
- New dependencies, major version bumps, the CI and release workflows, the Python version and releases
  are changes to discuss in an issue first.
- The purge deletes only inside a root holding the marker `.mcp-task-root`; never weaken that rule.
- Never commit a `.env`, a key or a token; examples use placeholder values only.
