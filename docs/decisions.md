# Design decisions

The architecture decisions of the project, each with its reason. Living: a change that reverses one
updates this file in the same pull request.

## Repository layout

- **One folder per server, each an autonomous uv project; `common/` shared by path; no uv workspace.**
  A workspace has a single lock for every member. One lock per server lets a server's dependencies move
  on their own, a release of one server never re-resolves another, and a server folder installs alone.
  The cost: common's dependencies appear in every server's lock, so CI runs `uv lock --check` on every
  project when `common/` changes.
- **The shared folder is `common/`, its package `mcp_server_base`.** `common/` is the repository-level
  slot of shared code; a package named `common` would be a catch-all name, so the package is named after
  its role. The repository's name guard lists the root folder `common/` as its one exception.
- **A minimal server, `server-template/`, is part of the repository and tested in CI.** A new server
  starts from working, checked code (`scripts/new_server.py <name>`) rather than from a description.

## Runtime

- **Python 3.15**, the newest CPython all the servers' dependencies support. It is pinned in every
  `.python-version`, in `requires-python` and in the Docker base image; a guard keeps the three equal.
- **Settings: configplusplus reads raw strings, common checks them.** configplusplus's cast errors quote
  the value (a secret would land in a startup error) and its required error stops at the first missing
  variable. `SettingsChecker` collects every problem and names variables and fixed reasons, never values.
- **Expected failures are refusals with a fixed label.** A `Refusal` carries a category only; any other
  exception becomes `internal_error` with a reference, and only its type goes to the log. Clients match on
  stable values, and no exception text, path or remote message leaves the server.
- **The liveness probe `GET /api/health` is the only unauthenticated route.** Process supervisors and
  gateways must see the server alive without holding its key; it returns the name and version only.

## Task files

- **Every tool that touches a local file takes a mandatory `task`.** Files live in `<root>/<task>/`; a
  tool reads only from the task's outbox, `<outbox_root>/<task>/`. There is no shared folder between
  tasks, so two tasks never collide on a file name.
- **Writes never overwrite.** A file is written into an anonymous inode, bounded in size, then linked to
  its name only if the name is free. A taken name is reported (`already_saved` for the same content,
  `already_exists` otherwise).
- **The purge acts only in a root holding the marker `.mcp-task-root`.** A misconfigured root (a home
  folder, a shared folder) is never touched; only direct children named like a task id and idle for the
  given number of days are removed; the report gives counts only.
- **Confinement of the task files.** The boundary is the deployment: a server container and the purge
  container mount only the drop root and the outbox root (plus the key file), so nothing else of the host
  can be read, written or removed. Inside the roots, every removal and read goes through folder
  descriptors opened without following links, on the root's own mount, and accepts a regular file with
  a single link only. These checks are not atomic with the unlink or the open: a concurrent writer of the
  outbox can still swap an entry in between. The effect stays inside the mounted roots, and a scheduled
  purge targets folders nobody touched for days, so this residual risk is accepted rather than adding a
  lock or a maintenance window.
- **A purge run is bounded.** Each scan is debited from the run's budget as it walks; the cost of a
  removal is reserved before anything is deleted, and a task the remaining budget cannot cover waits for a
  later run (`deferred`).

## Delivery

- **Every server installs two ways: uv and a Docker image.** The image is multi-stage on the official uv
  image, Python slim pinned by digest, the exact lock, a non-root fixed uid and gid as build arguments, a
  read-only root except the task folders, a `HEALTHCHECK` on the liveness probe and secrets read from
  files. CI builds and smoke-tests the image of every changed server.
- **Test doubles never ship.** A fake backend lives under the server's `tests/support/` and reaches only a
  `smoke` stage of its Dockerfile, built by `scripts/check_image.py`; the production stage stays last (the
  default target) and accepts only the real backend, so a wrong setting can never serve a fake.
- **Tags per server only (`<server>/vX.Y.Z`), no `common/` tag.** Nothing installs common alone: a
  server's tagged commit and its lock carry the exact common it was tested with.
- **A uv install uses `git archive` of the tag and `uv sync --locked --no-editable`.** The host needs no
  forge credential, installs exactly the tested lock, and the source folder can be replaced afterwards.
  `uv tool install git+…@<tag>` was rejected because it ignores `uv.lock`.
