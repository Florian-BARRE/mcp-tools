# The settings of dropbox

Read once from the environment at startup (`RUNTIME_CONFIG`, raw strings), then checked all at once: a
refused configuration names every variable at fault with a fixed reason, never a value, and the server
does not start (exit 1). A secret may be given directly or as a file, `<NAME>_FILE` (a Docker secret, a
root-only file), never both.

| Variable | Meaning | Default |
|---|---|---|
| `DROPBOX_HOST` | address to listen on | `127.0.0.1` (`0.0.0.0` in the image) |
| `DROPBOX_PORT` | port | required (`8000` in the image) |
| `DROPBOX_ALLOWED_HOSTS` | accepted `Host` headers, comma-separated | `127.0.0.1,localhost` |
| `DROPBOX_MCP_TOKEN` / `_FILE` | the bearer key the MCP client (or gateway) sends | required |
| `DROPBOX_MCP_TOKEN_NEXT` / `_FILE` | the next key, during a rotation | none |
| `DROPBOX_DROP_ROOT` | root of the task folders downloads go into (writable, marker `.mcp-task-root`) | required (`/data/drop` in the image) |
| `DROPBOX_MAX_FILE_MB` | the largest file downloaded, in MB | `100` |
| `DROPBOX_APP_KEY` | the Dropbox app's key | required |
| `DROPBOX_APP_SECRET` / `_FILE` | the Dropbox app's secret | required |
| `DROPBOX_REFRESH_TOKEN` / `_FILE` | the account's offline refresh token | required |
| `DROPBOX_ALLOWED_ROOTS` | the folders the tools may read, comma-separated, at most 20 (`/Clients,/Projects`); empty or `/`: the whole account | empty |
| `DROPBOX_TIMEOUT_S` | timeout of each Dropbox request, in seconds (1..300) | `60` |

## The Dropbox app and its authorization

The app needs only the scopes `account_info.read`, `files.metadata.read` and `files.content.read`; every
access token the server asks for is narrowed to them, whatever the app allows. The refresh token comes
from the account owner's offline authorization of that app (Dropbox's OAuth code flow with
`token_access_type=offline`); renewing it is the operator's job when the server reports `dropbox_auth_refused`.

## The startup check

`dropbox check` and `serve` first check the settings, then ask Dropbox who the account is (nothing
it returns is kept or shown) and resolve every allowed folder to its canonical path:

| Result | `check` | `serve` |
|---|---|---|
| accepted, every folder resolved | exit 0 | serves |
| Dropbox unavailable or rate limiting | exit 0 (deferred, logged) | serves; the tools refuse until the folders resolve on a later call |
| refused authorization, a folder that is not one, a malformed answer of a folder, an unexpected error | exit 1 | does not serve |

The log says only the public category (`startup check refused: dropbox_auth_refused: …`).
