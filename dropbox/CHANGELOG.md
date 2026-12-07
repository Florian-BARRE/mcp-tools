# Changelog

Released as tags `dropbox/vX.Y.Z` (guide: `../docs/guides/release.md`).

## 0.1.0

- First release, on `mcp-server-base` 0.1.0: the read-only tools `search`, `list_folder` and
  `get_metadata`, and `download`, which takes the mandatory `task` and writes into
  `<drop root>/<task>/` (answer: `local_path`, `relative_path`, `size`).
- Settings under the `DROPBOX_` prefix, secrets accepted as files, `MAX_FILE_MB` defaults to 100,
  `TIMEOUT_S` at most 300; a bad destination is `bad_path`.
- Named `dropbox` (folder, command, image `mcp-tools-dropbox`, tags `dropbox/vX.Y.Z`); the Python package
  is `dropbox_server` and the distribution `mcp-tools-dropbox`, as `dropbox` is the Dropbox SDK's name.
- Commands `serve`, `check`, `health`, `purge --days N`; installable with uv and as a Docker image.
