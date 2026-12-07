# Contributing to mcp-tools

Thank you for your interest. Bug reports, fixes and new servers are welcome.

## Before you start

- For a bug, open an issue with the server, its version, what you did, what you expected and what
  happened (never paste a key, a token or a private file).
- For a new feature, a new server, a new dependency or a change to the CI or release workflows, open an
  issue first to agree on the approach.
- Security problems are reported privately: see [`SECURITY.md`](SECURITY.md).

The repository's layout, commands and coding standards are in [`AGENTS.md`](AGENTS.md); its
architecture and design decisions are in [`docs/`](docs/README.md).

## Development setup

Requirements: [uv](https://docs.astral.sh/uv/) 0.13 or later (it installs Python 3.15) and, for image
tests, Docker.

```sh
cd <project>            # common, server-template or a server
uv sync --locked
```

## Running the checks

Run them before opening a pull request; CI runs the same commands.

```sh
uv run --no-project scripts/check_project.py <project>       # lock, format, lint, tests of one project
uv run --no-project scripts/check_project.py --all            # every project
uv run --no-project --with ruff==0.17.6 ruff check scripts tests
uv run --no-project --with pytest==9.2.0 pytest tests -q      # repository guards and scripts' tests
uv run --no-project scripts/check_install.py <server>         # install from an archive of HEAD (commit first)
uv run --no-project scripts/check_image.py <server>           # build and smoke-test the image (Docker)
```

To fix formatting: `cd <project> && uv run ruff format`.

## Adding a server

Follow [`docs/guides/new-server.md`](docs/guides/new-server.md). In short:

1. `uv run --no-project scripts/new_server.py <name>` copies `server-template/` under the new name.
2. `cd <name> && uv lock`, then `uv add` the server's own dependencies.
3. Replace the example notes with the server's `libs/` and `tools/`, its settings and its tests.
4. Write its `README.md`, `docs/README.md` and `CHANGELOG.md` (at `0.1.0`), and add it to the tables of
   [`README.md`](README.md) and [`docs/architecture.md`](docs/architecture.md).
5. Run the checks above; CI picks the new folder up by itself.

## Pull requests

- One topic per pull request, based on `main`, with a clear title in the form `type(scope): summary`
  (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`; the scope is the project folder or `repo`).
- Commit messages follow the same form, in English.
- Every behaviour change comes with a test; never skip or weaken a test or a structure guard.
- Update the documentation the change makes false (the project's `docs/`, `CHANGELOG.md`, and
  [`docs/decisions.md`](docs/decisions.md) for a design decision).
- A change to `common/` affects every server: bump common's version and run `uv lock` in each server
  when its API or dependencies change.
- The `ci-ok` check must be green before a merge.

## Releasing

Maintainers release one server at a time with a tag `<server>/vX.Y.Z` on `main`; the release workflow
builds and publishes its image. Steps: [`docs/guides/release.md`](docs/guides/release.md).

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
