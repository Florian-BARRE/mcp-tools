# Changelog

`common/` is not released on its own: a server's tag carries the exact common it was tested with. The
version here moves when the API changes, so a server's lock shows which one it uses.

## Unreleased

- The label of `bad_task` reads "task is your task id: 1 to 64 letters, digits, '_' or '-'" (the value
  `bad_task` is unchanged).

## 0.1.0

- First version: `HttpAppBuilder` (liveness, bearer keys, MCP streamable HTTP), `RefusalCategory`,
  `CommonCategory`, `Refusal`, `ToolBoundary`, `SettingsChecker`, `ServerSettings`, `TaskAreaSettings`,
  `LogSetup`, `TaskId`, `RelativePath`, `TaskDropArea`, `TaskOutbox`, `TaskPurger`, `ServerCli`,
  `ServerProgram`.
- Confinement of the task area: `MountIdReader`, same mount only, single-link reads, each folder checked
  in place after each call, descriptors closed on every failure.
- A purge that scans, then removes only what still matches its scan: bounded depth and entries per task
  and per run, every entry walked debited from the run's budget, a removal's maximal cost reserved before
  deleting (`changed`, `deferred`, `roots_failed` in the report).
- Guards at the HTTP/MCP boundary: `HostGuard`, `GuardedMCPServer` (fixed `unknown_tool` and
  `bad_arguments` refusals), `ErrorBodyGuard` (JSON-RPC errors and batches refused with fixed bodies,
  error tool results reduced to structured refusals) and `ThirdPartyLogs`.
