# Work Packages For Coding Agents

Use these as assignable units for Codex or Claude agents. Each package has a primary ownership boundary.

All packages must follow `docs/architecture/10-shared-contracts.md`. Shared status values, callback formats, DTO field names, and repository method semantics must not drift between packages.

## Package 0: Shared Contracts

Owned paths:

- `app/contracts/`
- `docs/architecture/10-shared-contracts.md`
- shared imports needed by other packages

Deliverables:

- Python enums or constants for domain status values.
- Dataclasses or typed DTOs for parser, chunker, figure matching, import, reading, and service results.
- App error/result primitives.
- No Telegram, PDF, or SQLite side effects.

This package may be implemented first or folded into Package A if one agent owns the foundation work.

## Package A: Docker And Project Foundation

Owned paths:

- `Dockerfile`
- `docker-compose.yml`
- `.env.example`
- `README.md`
- `config/`
- `app/config/`
- `app/contracts/`
- `app/main.py`

Deliverables:

- Runnable Docker service.
- Settings loader.
- Shared contract package skeleton.
- Bot startup entry point.
- Clear startup errors when token/config is missing.

Do not implement complex PDF parsing in this package.

## Package B: SQLite Storage Layer

Owned paths:

- `app/storage/`
- `scripts/init_db.py`
- `tests/unit/storage/`
- `tests/integration/storage/`

Deliverables:

- Migration runner.
- Initial schema.
- DB connection helpers.
- Repository interfaces for users, files, papers, chunks, figures, progress, bookmarks, settings.
- Transaction helper for reading progress updates.
- Method semantics aligned with shared contracts.

Do not place SQL in Telegram handlers.

## Package C: Telegram Command Shell

Owned paths:

- `app/bot/handlers/`
- `app/bot/keyboards/`
- `app/bot/callbacks/`
- `tests/unit/bot/`

Deliverables:

- `/start`, `/help`, `/papers`, `/scan`, `/import`, `/read`, `/settings`, `/progress`.
- Access control.
- Compact callback data parser.
- Inline keyboard builders.
- Callback grammar aligned with shared contracts.

Do not implement parser internals in this package.

## Package D: Inbox Scanner And File Tracking

Owned paths:

- `app/scanner/`
- `app/utils/hashing.py`
- `app/utils/filenames.py`
- `tests/unit/scanner/`

Deliverables:

- Recursive PDF scanner.
- Streaming SHA-256.
- Duplicate detection.
- File records in SQLite.
- Optional scan snapshot in `data/manifests`.

Do not treat JSON snapshots as source of truth.

Status: Completed. `InboxScanner` recursively scans PDFs, computes streaming SHA-256 hashes, records new files in SQLite, reports duplicates idempotently by hash, and can write human-readable scan snapshots.

## Package E: PDF Parser And Chunker

Owned paths:

- `app/parser/`
- `app/chunker/`
- parser and chunker repository integration points only when coordinated
- `tests/unit/parser/`
- `tests/unit/chunker/`
- `tests/fixtures/`

Deliverables:

- PyMuPDF text extraction.
- Single-column and double-column reading order heuristic.
- Title, section, subsection, paragraph detection.
- Chunk generation by paragraph count and target words.
- Chunk metadata persistence handoff.
- Parser and chunker DTOs aligned with shared contracts.

Do not add AI summarization, translation, or explanation.

## Package F: Figures, Captions, And Rendering

Owned paths:

- `app/figures/`
- `tests/unit/figures/`

Deliverables:

- Caption detection.
- Figure/table reference regex.
- Caption label matching.
- Page crop or full-page render fallback.
- Image metadata persistence handoff.
- Figure matching DTOs aligned with shared contracts.

Do not add AI image interpretation.

## Package G: Reading Service And `/papers`

Owned paths:

- `app/reading/`
- selected bot handlers that call reading service
- `tests/unit/reading/`
- `tests/integration/reading/`

Deliverables:

- Start/resume reading.
- Mark read and next.
- Previous chunk.
- Bookmark toggle.
- Paper status categories.
- Progress display.
- Idempotent callback behavior.
- Reading service return views aligned with shared contracts.

Make all progress updates transaction-safe.

## Package I: Import Orchestration

Owned paths:

- `app/importer/`
- selected bot upload and import handlers
- `tests/unit/importer/`
- `tests/integration/importer/`

Deliverables:

- Shared import pipeline for Telegram uploads and local inbox files.
- Canonical copy into `data/papers`.
- Duplicate handling by file hash.
- Parser pipeline invocation.
- Clear import and parse status transitions.

Do not put parsing heuristics directly in the import service.

Status: Completed for Phase 5. `ImportService` imports tracked local PDFs and Telegram uploads through a shared hash-based pipeline, copies files into canonical `data/papers` storage, creates one paper record per file hash, and invokes the Phase 5 pending parser stub. Full parser, chunker, and figure matching integration remains Package E/F work.

## Package H: MVP Hardening

Owned paths:

- `tests/`
- `docs/`
- `README.md`
- cross-module fixes as needed

Deliverables:

- Docker smoke test instructions.
- Parser failure handling tests.
- Restart persistence tests.
- Telegram length guard tests.
- Documentation updates.

Coordinate before changing module APIs owned by other packages.
