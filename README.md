# Local Telegram Paper Reader

A local-first, Dockerized Telegram bot for reading academic PDF papers as small original-text chunks.

This project is intentionally not an AI summarizer, translator, or paper explainer. It preserves the paper's original text and delivers it through a Telegram reading workflow.

## Current Status

Phase 1 project foundation is implemented. The repository now contains a minimal Dockerized Telegram bot, SQLite initialization, shared contract skeletons, and a local inbox scanner skeleton.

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

## Phase 1 Quick Start

1. Copy `.env.example` to `.env`.
2. Set `TELEGRAM_BOT_TOKEN` in `.env`.
3. Optionally set `ALLOWED_TELEGRAM_USER_IDS` to a comma-separated list of Telegram user IDs.
4. Build and run:

```bash
docker compose build
docker compose up
```

The bot starts with Telegram long polling and registers these skeleton commands:

- `/start`
- `/help`
- `/papers`
- `/scan`

`/scan` recursively checks `/app/data/inbox` for PDFs, computes SHA-256 hashes, normalizes filenames, and records file rows in SQLite. Importing, parsing, chunking, reading progress, and figure delivery are later phases.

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
