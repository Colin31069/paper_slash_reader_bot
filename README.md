# Local Telegram Paper Reader

A local-first, Dockerized Telegram bot for reading academic PDF papers as small original-text chunks.

This project is intentionally not an AI summarizer, translator, or paper explainer. It preserves the paper's original text and delivers it through a Telegram reading workflow.

## Current Status

Phases 1-5 are implemented. The repository now contains a minimal Dockerized Telegram bot, SQLite initialization and repositories, shared contracts, an access-controlled Telegram command shell, recursive local inbox scanning, Telegram PDF upload handling, and shared import orchestration for local and uploaded PDFs.

The Phase 5 parser is intentionally a metadata stub: imported PDFs become `papers` records with `parse_status = pending`, but original-text extraction, chunks, figures, captions, and reading delivery remain later phases.

Implementation should follow:

- `AGENTS.md`
- `CLAUDE.md`
- `docs/architecture/`
- `docs/architecture/10-shared-contracts.md`
- `docs/tasks/`

## MVP Goal

The MVP should support:

- Dockerized local execution.
- Telegram bot token configuration.
- Telegram PDF upload.
- Local folder PDF import from `data/inbox/`.
- PDF file hash tracking.
- SQLite persistence.
- Paper list and status management through `/papers`.
- Original-text parsing and chunk delivery.
- Reading progress with a single `Mark read and next` action.
- Basic figure/table image delivery with original captions.

## Quick Start

1. Copy `.env.example` to `.env`.
2. Set `TELEGRAM_BOT_TOKEN` in `.env`.
3. Optionally set `ALLOWED_TELEGRAM_USER_IDS` to a comma-separated list of Telegram user IDs.
4. Build and run:

```bash
docker compose build
docker compose up
```

The bot starts with Telegram long polling and registers these command-shell entries:

- `/start`
- `/help`
- `/papers`
- `/scan`
- `/import`
- `/read`
- `/settings`
- `/progress`

`/scan` recursively checks `/app/data/inbox` for PDFs, computes SHA-256 hashes, normalizes filenames, records file rows in SQLite, reports duplicates idempotently, and writes an optional human-readable snapshot under `data/manifests`.

`/import` lists local inbox PDFs ready for import. Selecting an import button copies the PDF to canonical hash-prefixed storage under `data/papers` and creates a paper record. Sending a PDF document directly to the bot uses the same import pipeline. Duplicate imports reuse the existing paper record instead of creating another one.

Chunking, reading progress commands, and figure delivery are later phases. Inline callbacks outside Phase 5 import are still routed to safe skeleton responses until those services are implemented.

## Local Development

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Initialize the SQLite database without starting Telegram:

```bash
python -m scripts.init_db
```

Run focused tests:

```bash
pytest
```

Runtime data stays under `data/` and is ignored by Git except for placeholder files.
