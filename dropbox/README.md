# dropbox

A read-only Dropbox MCP server on `common/` (package `mcp_server_base`). It searches one Dropbox account,
lists its folders, reads metadata, and downloads a file into the client's task folder
(`<drop root>/<task>/`). It never writes, moves, shares or deletes anything on Dropbox: its access tokens
are narrowed to the three read scopes, and it reads only the folders it is allowed.

| Tool | What |
|---|---|
| `search(query, path="", max_results=50)` | files and folders whose name or content matches |
| `list_folder(path="", limit=200, cursor="")` | one page of a folder; `cursor` gives the next |
| `get_metadata(path)` | one file or folder |
| `download(task, path, dest="")` | the file into `<drop root>/<task>/<dest>`, never over another file |

Details: [`docs/tools.md`](docs/tools.md); settings: [`docs/settings.md`](docs/settings.md); deployment
with uv or Docker: [`docs/deployment.md`](docs/deployment.md).

## Run

```sh
uv sync --locked
cp .env.example .env            # then fill it (never committed)
uv run --env-file .env dropbox check
uv run --env-file .env dropbox serve
```

Commands: `serve`, `check`, `health`, `purge --days N`, `--version` (exit codes: 0 done, 1 refused or failed,
2 usage).

## Test

```sh
uv run --no-project scripts/check_project.py dropbox   # from the repository root
uv run --no-project scripts/check_image.py dropbox     # the image, over a fake Dropbox
```

The tests never reach Dropbox: `tests/support/fakes/` holds a fake account, a fake SDK client and a fake
Dropbox at the HTTP level that the real SDK talks to. The smoke image (Docker stage `smoke`) adds that
fake; the production image does not contain it.
