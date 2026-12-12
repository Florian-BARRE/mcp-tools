# imap-mail

An MCP server for one mailbox over IMAP: it reads and searches the mailbox, sorts messages into folders,
lists and saves attachments into the caller's task folder, and writes drafts with a clean HTML layout
(safe for Outlook desktop), a signature, a reply quote, inline images, attachments and attached
messages. It opens IMAP itself over TLS with the server's certificate checked. It never sends, deletes,
expunges or flags a message, and reading never marks a message read.

| Tool | What |
|---|---|
| `list_folders`, `folder_status` | the folders, with their special use and counters |
| `list_messages`, `list_headers`, `search_messages` | message rows (with `seen` and `flagged`), paged; server-side search |
| `get_message` | one message, its body as text in pages, its attachments listed |
| `list_flagged` | the flagged messages of one folder or of all |
| `list_attachments` | the attachments of one message (winmail.dat unpacked, forwarded .eml opened), no content |
| `save_attachments` | writes them into `<drop_root>/<task>/<date> - <subject> - uid<uid>/`, never overwriting |
| `move_messages` | moves messages (IMAP MOVE, or a proved copy then removal on a server without it), giving their new uids |
| `create_folder`, `rename_folder` | creates or renames a folder (never INBOX nor a special folder) |
| `create_draft` | a draft (or a reply) in the drafts folder; files only from the task's `outbox/` and `drop/` |

Details: [`docs/tools.md`](docs/tools.md); settings: [`docs/settings.md`](docs/settings.md); deployment by
uv and Docker: [`docs/deployment.md`](docs/deployment.md).

## Run

```sh
uv sync --locked
cp .env.example .env            # then fill it (never committed)
uv run --env-file .env imap-mail check
uv run --env-file .env imap-mail serve
```

Commands: `serve`, `check`, `health`, `purge --days N`, `--version` (exit codes: 0 done, 1 refused or
failed, 2 usage).

## Test

```sh
uv run --no-project ../scripts/check_project.py imap-mail   # lock, format, lint, tests
uv run --no-project ../scripts/check_image.py imap-mail     # the image, on the sample mailbox (Docker)
```

The tests and the image smoke test never reach a real mailbox: they use the in-memory
`tests/support/sample/` mailbox.
