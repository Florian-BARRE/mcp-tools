# Changelog

Released as tags `imap-mail/vX.Y.Z`.

## 0.3.3

- `move_messages` also works on a server without MOVE that announces UIDPLUS (OVH): UID COPY (the
  server's COPYUID must prove every uid), then UID STORE `\Deleted` and UID EXPUNGE of those uids only.
  A server that announces MOVE (Gmail, Dovecot) keeps its single `UID MOVE`; one with neither is still
  refused (`move_unsupported`). New refusal `move_not_confirmed`: the copy is not proved or the originals
  could not be removed; they stay in their folder.

## 0.3.2

- `move_messages` reads MOVE support after the login: a server that lists MOVE only to an authenticated
  session is no longer refused with `move_unsupported`.

## 0.3.1

- Drafts force no text, link or background colour, so they stay readable in a dark theme
  (`IMAP_MAIL_LAYOUT_TEXT_COLOR` is empty by default); the layout takes the screen's width up to
  `IMAP_MAIL_LAYOUT_MAX_WIDTH_PX`, so nothing is cut on a phone.

## 0.3.0

- Drafts: `body` is Markdown. Titles, tables, sub-lists, code, rules and struck text are now formatted
  (Outlook-safe inline styles) instead of reaching the mail as raw signs; a list item may continue on
  indented lines and hold a code block; a numbered list keeps its first number. `-`, `*` and `+` start a
  bullet (`+` followed by a phone number stays text).

## 0.2.0

- One server for the whole mailbox: new reading tools (`list_folders`, `folder_status`, `list_messages`,
  `list_headers`, `search_messages`, `get_message`) and sorting tools (`move_messages`, `create_folder`);
  the 0.1.0 tools keep their names. Reading never marks a message read (EXAMINE, BODY.PEEK); a move is
  a single IMAP `UID MOVE`, refused on a server without MOVE.
- Drafts: every draft is HTML plus text, from a light markup in `body`, in a table layout safe for
  Outlook desktop; the mailbox's signature (`IMAP_MAIL_SIGNATURE_DIR`); a reply quotes the original and
  adds `Re: `; `attach_messages` attaches messages as `.eml`, each refused from its announced size
  against the draft's budget; `html_body` and the signature are parsed, checked against allowlists
  and rebuilt (`html_refused`).
- Bounded reads: whole-folder pages by message number, searches capped (`too_many_results`), header
  fields and bodies read as partial fetches, at most 1000 folders, `list_flagged` budgeted across
  folders (`truncated`). Drafts are never moved (`draft_protected`) and the drafts folder and the
  parents of special folders are never renamed. The TNEF parser's own diagnostics are silenced.
- Answers carrying mail text have a top-level `untrusted` notice.
- imap-tools is a direct dependency; the external package 0.1.0 used for the account and message
  building is gone.
- **Breaking settings**: the account is `IMAP_MAIL_ACCOUNT_HOST`, `_PORT`, `_USER`, `_PASSWORD` (or
  `_PASSWORD_FILE`); the sender and drafts folder are `IMAP_MAIL_FROM_ADDRESS`, `IMAP_MAIL_FROM_ADDRESSES`,
  `IMAP_MAIL_DRAFTS_FOLDER`; the former `POSTFACH_MCP_*` names and the draft format setting are no longer
  read. New: `IMAP_MAIL_IMAP_TIMEOUT_S`, `IMAP_MAIL_SIGNATURE_DIR`, `IMAP_MAIL_LAYOUT_*`.

## 0.1.0

- First version in mcp-tools on `mcp-server-base`: `list_attachments`, `save_attachments`, `list_flagged`,
  `rename_folder`, `create_draft`; a draft's files come only from the task's outbox (`outbox/…`) and drop
  folder (`drop/…`). Refusals are fixed categories. Docker image and `purge --days N`.
