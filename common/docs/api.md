# The API of `mcp_server_base`

Import everything from the package facade: `from mcp_server_base import ...`. `server-template/` uses every
part below and is the model to copy.

## A server in five pieces

1. **Settings**: `RUNTIME_CONFIG(EnvConfigLoader)` reads every variable as a raw string
   (`env_optional(NAME, default="")`, never `cast=`); a builder passes `RUNTIME_CONFIG.to_dict()` to a
   `SettingsChecker`, reads `ServerSettings.read(checker, PREFIX)`, `TaskAreaSettings.read(checker, PREFIX,
   with_outbox=...)` and its own values, then `checker.raise_if_problems()`.
2. **Libraries** (`libs/`): classes that do the work, using `TaskDropArea` and `TaskOutbox` for every local
   file, raising `Refusal(<category>)` for every expected failure.
3. **Tools** (`tools/`): one `ToolSet` per group; `register(mcp, boundary)` registers each tool function
   wrapped by `boundary.wrap(...)`.
4. **Program** (`entrypoint.py`): a `ServerProgram` (`name`, `version`, `load_settings`, `server_settings`,
   `task_roots`, `tool_sets`, optionally `startup_check`).
5. **Command**: `main()` returns `ServerCli(program, log_setup=LogSetup()).run(argv)`.

## HTTP (`HttpAppBuilder`)

`HttpAppBuilder(name, version).build(server_settings, tool_sets)` returns the ASGI app:

| Request | Answer |
|---|---|
| `GET /api/health` | `200 {"status": "ok", "server", "version"}`, no key needed |
| anything else whose `Host` is not one of `allowed_hosts` (bare or `:port`) | `421 {"error": "misdirected_request"}` |
| anything else with an `Origin` header (a browser page) | `403 {"error": "origin_refused"}` |
| anything else without `Authorization: Bearer <key>` (one of `mcp_keys`) | `401 {"error": "unauthorized"}` |
| `POST /mcp` with a key | MCP streamable HTTP, stateless, JSON answers |
| an MCP transport error (status 400 and above) | a fixed JSON-RPC error: `{"jsonrpc": "2.0", "id": null, "error": {"code", "message"}}` |

Keys are compared with `hmac.compare_digest`; `<PREFIX>MCP_TOKEN_NEXT` is accepted too during a rotation.
Nothing a client sends is repeated: the host check (`HostGuard`, against DNS rebinding) replaces the SDK's,
which logs the refused values; `ErrorBodyGuard` replaces the SDK's error bodies, which quote the parse or
validation error, keeping only the JSON-RPC code, and fixes every JSON-RPC error answered with HTTP 200 too
(an unknown method, resource or prompt: the code kept, a fixed message, no `data`). `GuardedMCPServer`
answers a tool call with an unknown name (`unknown_tool`) or arguments that fail the input schema
(`bad_arguments`) with a fixed refusal; a tool's own refusals keep their category and label. `LogSetup` routes the standard-library logging of the
libraries (mcp, uvicorn, starlette) through `ThirdPartyLogs`, which keeps a record's template without its
arguments (a fixed `detail withheld` for a preformatted message) and an exception's type only; uvicorn runs
without its access log.

## Refusals

- Declare a server's reasons as `class MyCategory(RefusalCategory)` with members `NAME = ("value", "fixed
  label")`. Labels are fixed English sentences: never a path, a remote text, a value or a secret.
- Raise `Refusal(MyCategory.NAME)`. The client reads `"<value>: <label>"`.
- `ToolBoundary` answers any other exception as `internal_error ... (ref <id>)` and logs only its type and
  the reference. A tool never catches `Exception` itself.
- `CommonCategory`: `bad_task`, `bad_path`, `not_found`, `not_a_file`, `too_large`, `too_many_files`,
  `already_exists`, `linked_file`, `disk_error`, `unknown_tool`, `bad_arguments`, `internal_error`.

## Settings

`SettingsChecker(raw)` methods return typed values and record problems (`"<NAME> <fixed reason>"`, never a
value): `text`, `secret` (`<NAME>` or `<NAME>_FILE`, never both), `positive_int`, `port`, `host`,
`host_list`, `writable_dir`, `readable_dir`; `raise_if_problems()` raises `ConfigError` with all of them.

| Variable (`<PREFIX>` = the server's, e.g. `DROPBOX_`) | Meaning | Default |
|---|---|---|
| `HOST` | address to listen on | `127.0.0.1` (`0.0.0.0` in the image) |
| `PORT` | port | required |
| `MCP_TOKEN` / `MCP_TOKEN_FILE` | the bearer key the MCP client (or gateway) sends | required |
| `MCP_TOKEN_NEXT` / `MCP_TOKEN_NEXT_FILE` | the next key, during a rotation | none |
| `ALLOWED_HOSTS` | accepted `Host` headers, comma-separated | `127.0.0.1,localhost` |
| `DROP_ROOT` | root of the task folders written into (writable) | required |
| `OUTBOX_ROOT` | root of the task folders read from (`with_outbox=True`) | required then |
| `MAX_FILE_MB`, `MAX_TOTAL_MB`, `MAX_FILES` | limits per file, per call, files per call | 100, 100, 10 |

## The per-task area

- **Every tool that writes or reads a local file takes a mandatory `task` argument**: the client's task id,
  `[A-Za-z0-9_-]{1,64}` (`TaskId`), else `bad_task`.
- Paths a client gives are relative to its task folder (`RelativePath`: no leading `/`, no empty, `.`,
  `..` or hidden part, at most 16 levels and 512 characters), else `bad_path`.
- `TaskDropArea(drop_root, max_file_bytes)`: `write_new(task, path, chunks) -> WrittenFile` writes
  `<drop_root>/<task>/<path>` through an unnamed file linked at the end: nothing is overwritten
  (`already_exists`), a link on the way is refused (`bad_path`), an iterator that raises leaves nothing.
  `open_existing(task, path)` opens what is already there, to compare. `folder_path(task)`.
- `TaskOutbox(outbox_root, max_file_bytes=, max_total_bytes=, max_files=)`: `read(task, paths)` reads only
  regular files of `<outbox_root>/<task>/`, with the limits. A draft attaches only from there.
- Confinement (`AnchoredDirectory`), for both: every folder is opened from its parent's descriptor without
  following a link and must sit on the root's own mount (`MountIdReader`, the `mnt_id` of
  `/proc/self/fdinfo`: a bind mount under a root is refused as `bad_path`; an unreadable mount id is a
  `disk_error`); a file is read only when it is regular with a single link (`linked_file` otherwise); after
  a write or a read the folder must still sit where it was opened, else `bad_path` (a file just written
  into a folder moved out of the root is taken back first). Every descriptor is closed on every failure.
  What this assumes of the host: the drop root is writable by the server alone, the outbox by the clients
  and read by the server, `fs.protected_hardlinks=1` (docs/guides/docker.md).
- Answers give `local_path` (absolute, for the client to copy with `cp -n`) and `relative_path`.

## The purge

`<server> purge --days N` (`TaskPurger`) removes the direct children of each task root that are real folders
named like a task id and in which nothing changed for N days. It acts only on a root holding the marker file
`.mcp-task-root` (created by the installation, never by the server), never follows a link nor enters
another mount, and reports counts only. Each task is scanned first into a snapshot (inode and modification
time of every entry), then removed only as far as it still matches: a folder must keep its inode, mount,
time, path and names, an entry its inode and time right before its unlink, and folders go with `rmdir`
(empty only); a task changed meanwhile is left (`changed`). Bounds: 32 folder levels and 100 000 entries per
task (`too_large`), 1 000 000 entries per run and 10 000 entries listed per root (`deferred`). Exit 1 when
a root was skipped or failed, a task could not be read or removed, or a bound deferred work. A scan
is debited from the run as it walks, failed scans included. A removal visits at most the entries its scan
counted (each folder listed once more, each entry checked once before its unlink): that maximal cost is
reserved before anything is deleted, and a task the remaining budget cannot cover is `deferred`.

A run starts from the top of each root (no resume cursor). When the same tasks stay `deferred` run after
run (large or failing tasks at the top of the listing spend the budget first), the operator:

1. reads the report line of the last runs (`too_large`, `changed`, `failed`, `deferred`: counts only);
2. finds the biggest task folders of the root, e.g. `du -s --inodes <root>/* | sort -n | tail`;
3. checks that the work of each of those tasks is finished, then removes or archives those folders by hand;
4. runs `<server> purge --days N` again until it exits 0.

The confinement boundary is the deployment: the server and purge containers mount only the two roots, so
nothing outside them is reachable. Inside them, the checks reduce but do not exclude what a concurrent
writer of the outbox can swap between a check and an unlink or open: that residual risk stays inside the
roots and is accepted ([`docs/decisions.md`](../../docs/decisions.md) at the repository root,
"Confinement of the task files").

## The command line

`<server> serve | check | health | purge --days N | --version`; exit codes 0 done, 1 refused settings,
failed check or partial purge, 2 usage. `startup_check()` returns `PASSED`, `DEFERRED` (serve anyway, the
dependency is down for now) or `FAILED` (stop: only the operator can fix it).
