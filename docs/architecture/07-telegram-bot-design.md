# Telegram Bot Design

## Commands

| Command | Purpose |
|---|---|
| `/start` | Register or update the user and show the main entry points |
| `/help` | Explain commands and product boundaries |
| `/papers` | Show all imported papers grouped by status |
| `/import` | Show local inbox files that can be imported |
| `/read` | Continue the active or selected paper |
| `/settings` | Change reading granularity and image delivery settings |
| `/progress` | Show progress for the active paper |
| `/scan` | Scan local inbox for PDF files |

## Required Buttons

| Button | Meaning |
|---|---|
| `Start reading` | Start or resume a paper |
| `Mark read and next` | Mark current chunk read and send next chunk |
| `Previous chunk` | Show previous chunk |
| `Bookmark` | Toggle bookmark for current chunk |
| `Current progress` | Show progress |
| `Reading settings` | Open settings |
| `Stop reading` | Stop active session |
| `Select paper` | Open paper selector |
| `Reparse` | Re-run parser pipeline |

Button labels may include emoji in the Telegram UI, but callback data must remain compact ASCII.

## Callback Data

Keep callback data short:

| Action | Format |
|---|---|
| Start paper | `p:s:{paper_id}` |
| Open paper | `p:o:{paper_id}` |
| Next | `r:n:{paper_id}:{chunk_id}:{version}` |
| Previous | `r:p:{paper_id}:{chunk_id}` |
| Bookmark | `b:t:{chunk_id}` |
| Progress | `r:g:{paper_id}` |
| Reparse | `p:rr:{paper_id}` |
| Import file | `i:f:{file_id}` |
| Settings | `s:o` |

If this is not enough, use `cb:{token}` and store payload in `callback_tokens`.

## Idempotent Next Logic

The combined `Mark read and next` action must be idempotent:

1. Open a transaction.
2. Load `user_progress`.
3. Compare callback `chunk_id` and `progress_version`.
4. If already handled, answer callback without advancing.
5. Insert `chunk_reads` with `INSERT OR IGNORE`.
6. Update `user_progress`.
7. Commit.
8. Send next chunk.

## Restart Recovery

No active reading state should exist only in memory. After restart:

- `/read` must load the active session or latest progress.
- `/papers` must reconstruct categories from SQLite.
- Old callback buttons should fail safely if their version is stale.

## Telegram Length Guards

- Chunk messages are split before the Telegram 4096-byte message limit.
- The reading keyboard is attached only to the final part of a split chunk.
- Figure/document captions stay under the 1024-byte caption limit.
- When the original caption is too long for the media caption, send it as one or more separate text messages.

## Multi-User Rule

Users share parsed paper/chunk/figure records, but progress, settings, sessions, and bookmarks are per user.
