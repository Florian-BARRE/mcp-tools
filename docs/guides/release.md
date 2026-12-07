# Releasing a server

A server is released by a tag on main; `common/` is never released alone (the server's tag carries it).

1. On a branch: bump `version` in `<server>/pyproject.toml` (SemVer), `uv lock` in the server folder, add
   the version to its `CHANGELOG.md` (and to `common/CHANGELOG.md` when common changed). Merge it.
2. Tag the merge commit on main: `git tag <server>/vX.Y.Z <sha> && git push origin <server>/vX.Y.Z`
   (a maintainer with write access).
3. The `release` workflow checks that the tag matches the version, builds the image and pushes
   `ghcr.io/<namespace>/mcp-tools-<server>:X.Y.Z`.
4. Operators pin the tag (uv install, [`install.md`](install.md)) or the image (Docker, [`docker.md`](docker.md)).

Check a tag installs before pinning it: `uv run --no-project scripts/check_install.py <server> --ref <server>/vX.Y.Z`.
