# Design: imap-mail 0.2.0, one IMAP server per mailbox

> Dated design record (07/12/2026), written before the code of 0.2.0. The living descriptions are
> [`tools.md`](tools.md) and [`settings.md`](settings.md); where they differ, they win.

## 1. Need

One MCP server per mailbox gives a client everything it needs on that mailbox over IMAP: read and
search, sort into folders, list and save attachments, and write drafts with a clean HTML layout, a
signature, a reply quote, inline images, attachments and attached messages. Version 0.1.0 covered
attachments, flagged messages, folder renaming and drafts only, and depended on an external package for
its account settings and message building; 0.2.0 covers the whole mailbox with **imap-tools** as its only
IMAP dependency.

## 2. The tools

All tools work on the one mailbox of the instance. `folder` is a full path as `list_folders` gives it
(Unicode; the server encodes modified UTF-7 itself). `uid` / `uids` are digit strings, valid in their
folder (`folder_status` gives `uidvalidity`, so a caller can tell they changed). Every list is bounded;
every expected failure is a refusal `<category>: <fixed label>` (no path, address, name, server text or
secret). Contracts in detail: [`tools.md`](tools.md).

| Tool | Family | Effect on the mailbox |
|---|---|---|
| `list_folders` | reading | none |
| `folder_status` | reading | none |
| `list_messages` | reading | none |
| `list_headers` | reading | none |
| `search_messages` | reading | none |
| `get_message` | reading | none (never marks read) |
| `list_flagged` | reading | none |
| `list_attachments` | attachments | none |
| `save_attachments` | attachments | none (writes the task's drop folder) |
| `move_messages` | sorting | moves messages (IMAP MOVE) |
| `create_folder` | sorting | creates a folder |
| `rename_folder` | sorting | renames a folder |
| `create_draft` | drafts | appends one draft |

Thirteen tools. The lists show `seen` and `flagged` on every row, so a sorting client does not have to
cross `list_messages` with `list_flagged`. Every answer carrying text from a mail has a fixed top-level
`untrusted` notice. `get_message` gives the body in pages (`max_body_chars`, `body_offset`,
`next_offset`) and the attachments numbered as `list_attachments` numbers them (`attachments`,
`attachment_count`), never their content nor raw HTML.

## 3. What is never implemented

No SMTP at all (no send tool, no send option); no delete, no EXPUNGE, no `\Deleted`; no mark read or
unread, no flag or unflag (no `STORE` command at all); no emptying nor deleting a folder; no change or
deletion of a draft; no APPEND outside the drafts folder. Reading never sets `\Seen`: every read path
selects the folder with **EXAMINE** (read-only) and fetches with **BODY.PEEK**; only `move_messages`
selects read-write. A structure guard and the protocol tests enforce it (section 7).

## 4. The IMAP layer

**imap-tools (`>=1.16,<2`), not raw imaplib.** It gives the modified UTF-7 folder codec, FETCH parsing
with `mark_seen=False` (`BODY.PEEK[]`), search criteria with quoting, bulk fetch and the announced size
before the body. Raw imaplib would mean rewriting response parsing and the UTF-7 codec. Its destructive
helpers (`delete`, `flag`, `move` with its COPY + EXPUNGE fallback, `folder.delete`) are never called.
`move_messages` reads the capabilities after the login: with `MOVE` (RFC 6851: Gmail, Dovecot) it sends a
single `UID MOVE`; without it but with `UIDPLUS` (RFC 4315: OVH) `ImapCopyExpunge` does `UID COPY`, checks
that COPYUID maps every uid, then `UID STORE \Deleted` and `UID EXPUNGE` of those uids only (a plain
EXPUNGE would also erase any message already marked deleted in the folder); with neither it is refused
(`move_unsupported`). If the copy is not proved or the originals cannot be removed, they stay
(`move_not_confirmed`).

**Our own contract** (`libs/mailbox_access/`): `Mailbox.open()` gives a `MailboxSession` with exactly
`folders`, `status`, `page`, `fetch`, `flagged`, `thread_headers`, `move`, `create_folder`, `rename`,
`append_draft`. `ImapMailbox` is the real one, `SampleMailbox` the in-memory one of the tests and the
smoke image.

- **TLS verified**: system authorities, certificate and host name checked before LOGIN; implicit TLS
  only (no STARTTLS, no plain IMAP).
- **Timeouts**: every socket operation (`IMAP_MAIL_IMAP_TIMEOUT_S`, 5 to 120 s, 30 by default); one fresh
  connection per call, always logged out.
- **Bounded reads**: every list has a ceiling; a search fetches the headers of the requested page only;
  a message over `IMAP_MAIL_MAX_MESSAGE_MB` is refused from its announced size; bodies and quotes are
  sliced; STATUS on at most 500 folders.
- **Errors**: any socket, TLS, timeout, imaplib or imap-tools failure is `mailbox_unavailable`; the log
  names the error's type only. Remote text, local paths and secrets never reach a log line or a refusal.

## 5. Drafts

- **Body**: Markdown, the form a language model writes by itself, limited to what a mail shows (titles,
  paragraphs, lists and sub-lists, tables, quotes, code, rules, inline marks), rendered **twice from
  the same parse**: an HTML fragment (every text escaped, links only `https:`, `http:`, `mailto:`) and a
  clean text. `html_body`, optional, replaces the HTML fragment only: it is tokenized with the standard
  library's HTML parser (attribute values decoded as a browser does), checked against allowlists of
  tags, attributes, URL schemes and CSS properties (`html_refused` otherwise), and rebuilt from the
  accepted tokens, so what is sent is exactly what was checked. No element can run code or load a
  remote resource when the draft is opened.
- **Layout**: a built-in table template with inline styles only, safe for Outlook desktop (Word engine):
  no `<style>`, no flex or grid, explicit widths, sizes in px with `mso-line-height-rule:exactly`, quotes
  as one-cell bordered tables, images by `cid:` with width and height. Font, size, colour and width are
  settings (Arial 14 px, no forced colour or
  background, at most 680 px by default). Every draft is `multipart/alternative`: text
  first, HTML second.
- **Signature**: one per mailbox, read once at startup from `IMAP_MAIL_SIGNATURE_DIR` (`signature.html`,
  optional `signature.txt`, its images), checked like an `html_body`; added before the reply quote, on
  new drafts and replies (`signature=false` leaves it out).
- **Reply**: `In-Reply-To` and `References` set, `Re: ` added unless present, the original quoted under
  the draft by default (bounded to 20 000 characters; `quote_original=false` leaves it out). Recipients
  stay the caller's.
- **Files**: attachments and inline images from the task's `outbox/` and `drop/` folders only, checked by
  extension and content; `attach_messages` (at most 5) attaches messages of the mailbox as `.eml`, read
  with BODY.PEEK. Everything counts in the same file ceiling and total size.
- **MIME tree**: `mixed( alternative( text/plain, related( text/html, images ) ), attachments…,
  message/rfc822… )`, a level collapsed when it would hold one part. Appended with `\Draft \Seen`.

## 6. Design choices

1. **Signature and layout are configuration**: one signature folder per mailbox and four layout
   settings with neutral defaults; no signature ships with the package (tests and docs use a neutral
   example).
2. **Reply quote and `Re: ` by default**, both can be left out per draft.
3. **Every draft is HTML plus text**: no text-only drafts.
4. **One dependency for IMAP**: imap-tools, direct; no other new package (the Markdown rendering is a small
   renderer of its own, no Markdown library).
5. **Tool names are stable**: the 0.1.0 tools keep their names and contracts, the new ones take the
   usual names of mail MCP servers.
6. **Outlook-safe HTML**: the layout uses only the subset Outlook desktop renders faithfully, and a test
   checks the rendered HTML stays within it.

## 7. Tests (never a real mailbox, never a secret)

- **Units** per class on the in-memory `SampleMailbox` and the `FakeImapBox` double of imap-tools.
- **A fake IMAP server** (`tests/support/fakes/`, standard library, TLS with a throwaway certificate)
  records every command: reads use EXAMINE and BODY.PEEK only; a move is a single `UID MOVE`, or on a server
  without MOVE but with UIDPLUS a COPY then a UID EXPUNGE of the moved uids only; a server with neither
  is refused with nothing sent; folder names round-trip in modified UTF-7; a stalled server
  times out; a refused login leaks nothing; a draft is appended with `\Draft \Seen`.
- **Guards** (`tests/structure/`): no SMTP import, no destructive imap-tools call, no destructive IMAP
  command string; plus the layer, header and size guards.
- **Image smoke** (`docker/smoke_calls.json`): one call per tool family on the sample mailbox.

## 8. Risks

- Some clients flatten paragraph margins in a draft they reopen; the layout spaces paragraphs with
  margins in px, which Outlook keeps.
- A server with neither MOVE nor UIDPLUS cannot be sorted (`move_unsupported`).
- `get_message` paging by characters is stable while the message exists (uids change only with
  `uidvalidity`).
