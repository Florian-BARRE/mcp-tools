# Settings of imap-mail

Read once at startup from the environment (`RUNTIME_CONFIG`, raw strings), checked all together: a
refused configuration stops `serve` and `check` with every problem named by its variable and a fixed
reason, never its value.

## This server (`IMAP_MAIL_*`)

| Variable | Meaning | Default |
|---|---|---|
| `HOST` | address to listen on | `127.0.0.1` (`0.0.0.0` in the image) |
| `PORT` | port | required (`8000` in the image) |
| `ALLOWED_HOSTS` | accepted `Host` headers, comma-separated | `127.0.0.1,localhost` |
| `MCP_TOKEN` / `MCP_TOKEN_FILE` | the bearer key the MCP client sends (one of the two) | required |
| `MCP_TOKEN_NEXT` / `MCP_TOKEN_NEXT_FILE` | the next key, during a rotation | none |
| `DROP_ROOT` | root of the task folders attachments are saved into (writable) | required |
| `OUTBOX_ROOT` | root of the task folders a client hands a draft's files in (readable) | required |
| `MAX_FILE_MB` | largest attachment saved | 100 |
| `MAX_FILES` | most files (attachments, inline images, attached messages) of a draft; above 10 is refused | 10 |
| `MAX_TOTAL_MB` | read by common; not used by imap-mail (a draft's total is `DRAFT_TOTAL_MB`) | 100 |
| `MAX_MESSAGE_MB` | largest message read whole (refused from its announced size first) | 200 |
| `DRAFT_FILE_MB` | largest file of a draft | 15 |
| `DRAFT_TOTAL_MB` | largest sum of a draft's files | 16 |
| `DRAFT_MESSAGE_MB` | largest draft written, encoded | 23 |

The draft limits are today's: Gmail refuses a message over 25 MB (decimal); base64 with CRLF adds about
37 %, so 16 MiB of files leave room for the bodies and headers in a 23 MiB draft.

## The mailbox account

imap-mail connects itself, a fresh connection per call: implicit TLS with the server's certificate and
host name checked against the system's trusted authorities (an untrusted certificate stops the connection
before LOGIN), a timeout on every operation. Any failure (unreachable, TLS, timeout, refused login) is
`mailbox_unavailable`; the log names the error's type only.

| Variable | Meaning | Default |
|---|---|---|
| `ACCOUNT_HOST` | the IMAP server | required |
| `ACCOUNT_PORT` | its port (implicit TLS) | 993 |
| `ACCOUNT_USER` | the login | required |
| `ACCOUNT_PASSWORD` / `ACCOUNT_PASSWORD_FILE` | the password, or a file holding it (one of the two) | required |
| `IMAP_TIMEOUT_S` | timeout of every IMAP operation, 5 to 120 seconds | 30 |
| `DRAFTS_FOLDER` | where drafts are appended | the folder flagged `\Drafts`, else `Drafts` |
| `FROM_ADDRESS` | the default sender identity (`Name <address>` or an address) | `ACCOUNT_USER` |
| `FROM_ADDRESSES` | other identities `from_address` may pick, comma-separated | none |

## The look of drafts

| Variable | Meaning | Default |
|---|---|---|
| `LAYOUT_FONT` | font stack: letters, digits, spaces, commas, quotes, dashes | `Arial, Helvetica, sans-serif` |
| `LAYOUT_FONT_SIZE_PX` | text size, 10 to 24 | 14 |
| `LAYOUT_TEXT_COLOR` | text colour, `#rrggbb`; empty: the reading client's own (follows a dark theme) | empty |
| `LAYOUT_MAX_WIDTH_PX` | width of the layout table, 400 to 1200 | 680 |
| `SIGNATURE_DIR` | the folder of the mailbox's signature (below) | none: no signature |

### The signature folder

Read once at startup; a problem stops `check` and `serve` with a fixed reason, never a path or a
content. The folder holds at most 20 regular files (no link, hidden files ignored), each at most 256 KB:

- `signature.html` (required): an HTML fragment, at most 20 000 characters, checked like an `html_body`
  (inline styles, tables, images by `cid:<file name>` with `width` and `height`);
- `signature.txt` (optional): its text version, else derived from the HTML;
- the images it shows: png, jpg or gif, at most 5, 200 KB each, each one shown by the HTML.

A neutral example:

```html
<table cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;">
  <tr><td style="font-family:Arial, Helvetica, sans-serif;font-size:14px;">
    <b>Prénom Nom</b><br>Exemple SAS<br>
    <img src="cid:logo.png" width="120" height="40" alt="Exemple SAS">
  </td></tr>
</table>
```

with `signature.txt` holding `Prénom Nom` and `Exemple SAS` on two lines, and `logo.png` (120 × 40) next
to them. Mount the folder read-only.

## Startup check

`check` and `serve` open the mailbox once. Unreachable or refused, the check is **deferred**: `serve`
starts anyway and the tools answer `mailbox_unavailable` until the mailbox answers.
