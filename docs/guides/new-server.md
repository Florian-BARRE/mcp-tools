# Adding a new MCP server

1. **Name it**: lower-case words joined by `-`, saying what it serves (`calendar-files`). The command,
   the folder, the image (`mcp-tools-<name>`) and the variable prefix (`CALENDAR_FILES_`) follow from it.
2. **Copy the template**: `uv run --no-project scripts/new_server.py <name>`. It renames the package,
   the classes, the variables and the Dockerfile; it refuses an existing name.
3. **Lock**: `cd <name> && uv lock`, then add the server's own dependencies with `uv add <package>`.
4. **Replace the example**: remove `libs/notes/` and `tools/note_tools.py`; write the server's packages in
   `libs/` (one responsibility each, a `RefusalCategory` for its reasons) and its tool sets in `tools/`.
   Every tool that reads or writes a local file takes `task` and goes through `TaskDropArea` or
   `TaskOutbox`. Keep the tests' tree mirrored (`tests/<path>/<units|integration>/test_<subject>.py`) and
   update the table of `tests/structure/imports/test_layers.py` when a top-level part is added.
5. **Settings**: add the server's variables to `config/runtime/runtime_config.py` (raw strings), to its
   settings builder and to `.env.example` (names only). A secret's name contains `TOKEN` or `SECRET` and
   accepts a `_FILE` variant (`SettingsChecker.secret`).
6. **Startup check**: override `startup_check()` when the server depends on a remote service.
7. **Docker**: if the smoke test needs extra variables (a fake account), put them in
   `<name>/docker/smoke.env` (no secret: it is committed). A server whose real calls need a remote
   service tests them against a double that never ships: the double lives in `tests/support/`, a
   `<name>/Dockerfile.dockerignore` (BuildKit's per-Dockerfile ignore file: the root rules plus
   `!<name>/tests/support`) lets it into the build context, and a stage `FROM <base> AS smoke` adds it
   and runs the server on it; `scripts/check_image.py` builds `--target smoke` when that stage exists.
   The production stage (`runtime`) stays the **last** stage, so a build without `--target` gives it
   (model: `imap-mail/Dockerfile`). A server without outbox (no `<PREFIX>OUTBOX_ROOT` in its
   `.env.example`) gets its stale purge task in the drop root.
8. **Docs**: its `README.md` (what it serves, its tools, run, test), `CHANGELOG.md` at `0.1.0`, and a line in
   [`../architecture.md`](../architecture.md).
9. **Check**: `uv run --no-project scripts/check_project.py <name>`, `scripts/check_install.py <name>` (after
   a commit), `scripts/check_image.py <name>`. CI picks the folder up by itself.
