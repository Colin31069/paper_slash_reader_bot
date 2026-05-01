# Implementation Roadmap

## Phase 1: Project Foundation And Docker

Goal: Create the runnable project skeleton.

Tasks:

- Create Python package structure.
- Add Dockerfile and docker-compose.yml.
- Add `.env.example`.
- Add config loading skeleton.
- Add shared contract module skeleton aligned with `docs/architecture/10-shared-contracts.md`.
- Add SQLite initialization skeleton.
- Add Telegram bot startup skeleton.
- Add `/start`, `/help`, `/papers`, `/scan` skeleton commands.
- Add inbox scanner skeleton.
- Add minimal README.

Done when:

- `docker compose build` succeeds.
- Bot starts with a valid token.
- `/start`, `/help`, `/papers`, and `/scan` return basic replies.
- SQLite persists under `data/db`.
- Initial code structure does not contradict shared contracts.

## Phase 2: Telegram Bot Basic Commands

Goal: Implement the bot command shell.

Tasks:

- Register command handlers.
- Add access control by Telegram user ID.
- Add consistent reply formatting.
- Add keyboard builder module.
- Add callback dispatcher skeleton.

Done when:

- Users can run core commands.
- Unauthorized users are rejected.
- Callback data can be parsed and routed.

## Phase 3: SQLite Schema And Repositories

Goal: Implement durable state.

Status: Completed in the Phase 3 storage implementation.

Tasks:

- Create migration runner.
- Implement schema tables.
- Add repository classes.
- Add transaction helpers.
- Enable foreign keys.
- Attempt WAL mode.

Done when:

- Tests can initialize a clean DB.
- Repositories can create users, files, papers, chunks, and progress records.
- Storage integration tests cover chunk, figure, progress, bookmark, and settings repositories.

## Phase 4: Inbox Scanner And File Tracking

Goal: Track local PDFs.

Status: Completed in the Phase 4 scanner implementation.

Tasks:

- Recursively scan `data/inbox`.
- Compute streaming SHA-256.
- Normalize filenames.
- Detect duplicates by hash.
- Update `files`.
- Produce optional scan snapshot under `data/manifests`.

Done when:

- `/scan` shows new, duplicate, and failed files.
- Re-running `/scan` is idempotent.
- Scan snapshots can be written under `data/manifests` for human inspection only.

## Phase 5: PDF Upload And Import

Goal: Import PDFs from Telegram and local inbox.

Status: Completed with a Phase 5 metadata parser stub. Full text parsing and chunk creation remain Phase 6.

Tasks:

- Handle Telegram document uploads.
- Validate PDF file type.
- Store files canonically under `data/papers`.
- Implement `/import` list and selection.
- Invoke parser pipeline stub.

Done when:

- A Telegram PDF and a local PDF can become paper records.
- Duplicate imports do not create duplicate papers.
- Imported paper records currently use `parse_status = pending` until the Phase 6 parser/chunker replaces the stub.

## Phase 6: PDF Text Parsing And Chunking

Goal: Generate original-text chunks.

Status: Completed.

Tasks:

- Extract text blocks with PyMuPDF.
- Implement basic reading order.
- Detect title, sections, subsections, paragraphs.
- Generate chunks by target words or paragraph count.
- Persist chunks and links.

Done when:

- A normal PDF becomes ordered chunks.
- Chunk text is sent without rewriting or summarization.

## Phase 7: Multi-Paper Management

Goal: Implement `/papers`.

Status: Completed.

Tasks:

- Group papers by unread, reading, completed, failed.
- Show progress percentage and last read time.
- Add paper detail view.
- Add actions: continue, restart, progress, bookmarks, reparse, delete reading record.

Done when:

- Multiple papers can be managed from Telegram.

## Phase 8: Reading Progress And Inline Keyboard

Goal: Implement the reading loop.

Status: Completed.

Tasks:

- Start reading.
- Send current chunk.
- Implement `Mark read and next`.
- Implement previous chunk.
- Implement bookmark toggle.
- Implement progress display.
- Make next idempotent.

Done when:

- Repeated callback clicks do not skip chunks.
- Progress survives restart.

## Phase 9: Figures And Captions

Goal: Send figures/tables after related text chunks.

Status: Completed.

Tasks:

- Detect captions.
- Render figure crop or full page fallback.
- Detect figure/table references in chunks.
- Link chunks to figures.
- Send image document plus original caption.

Done when:

- A chunk referencing `Fig. 1` can be followed by the matching image when available.

## Phase 10: Error Handling, Tests, And Documentation

Goal: Harden the MVP.

Status: Completed in the Phase 10 hardening pass.

Tasks:

- Add parser failure states.
- Add scanned PDF fallback.
- Add Telegram message splitting.
- Add Docker restart tests.
- Add fixture tests.
- Update README.

Done when:

- MVP can be used locally with clear failure messages.

Implementation notes:

- Parser output with too little extractable text is persisted as `unsupported_scanned`.
- Parser output with no readable paragraphs is persisted as `failed` instead of remaining in `parsing`.
- Telegram chunk messages and separate figure captions are split before hitting Telegram byte limits.
- Restart persistence is covered by reopening the SQLite database and resuming stored progress.
- README and agent handoff documents reflect the current MVP behavior.
