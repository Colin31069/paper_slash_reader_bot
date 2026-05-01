# Phase 1 Development Prompt

Use this prompt for the first implementation agent.

```text
You are implementing Phase 1 of the Local Telegram Paper Reader project.

Read first:
- AGENTS.md
- CLAUDE.md
- docs/architecture/00-overview.md
- docs/architecture/02-system-architecture.md
- docs/architecture/03-data-model.md
- docs/architecture/10-shared-contracts.md
- docs/tasks/roadmap.md
- docs/tasks/work-packages.md

Goal:
Create a minimal runnable Dockerized Telegram bot foundation with SQLite initialization and local inbox scan skeleton.

Hard rules:
- Do not implement AI summary, translation, explanation, or image interpretation.
- Do not implement complex PDF parsing yet.
- Keep all runtime data under data/ volumes.
- Use SQLite as the formal state store.
- Keep Telegram callback data compact.
- Follow the shared contracts for status values, callback formats, DTO field names, and repository method semantics.
- Use English for code and docs.

Create or update:
1. Dockerfile
   - Python 3.12 slim.
   - Install requirements.
   - Run `python -m app.main`.

2. docker-compose.yml
   - Service name: `telegram-paper-reader-bot`.
   - Use `.env`.
   - Mount:
     - `./data/inbox:/app/data/inbox`
     - `./data/papers:/app/data/papers`
     - `./data/extracted:/app/data/extracted`
     - `./data/db:/app/data/db`
     - `./data/logs:/app/data/logs`
     - `./config:/app/config:ro`
   - `restart: unless-stopped`.

3. Python package skeleton
   - `app/main.py`
   - `app/config/settings.py`
   - `app/contracts/`
   - `app/storage/db.py`
   - `app/scanner/inbox_scanner.py`
   - `app/bot/handlers/start.py`
   - `app/bot/handlers/help.py`
   - `app/bot/handlers/papers.py`
   - `app/bot/handlers/scan.py`
   - `app/bot/keyboards/`
   - `app/bot/callbacks/`
   - `app/utils/hashing.py`
   - `app/utils/filenames.py`

4. SQLite initialization
   - Add initial schema for:
     users, files, papers, chunks, figures, chunk_figures,
     reading_sessions, user_progress, chunk_reads, bookmarks,
     settings, callback_tokens.
   - Enable foreign keys.
   - Attempt WAL mode.
   - Add `scripts/init_db.py`.

4a. Shared contracts skeleton
   - Add Python modules under `app/contracts/` for:
     - enums/status constants
     - service result and app error types
     - parser/chunker/figure/import/reading DTO stubs
   - The modules may be minimal, but names and fields should follow `docs/architecture/10-shared-contracts.md`.

5. Telegram bot startup
   - Load env/config.
   - Require `TELEGRAM_BOT_TOKEN`.
   - Start long polling.
   - Register `/start`, `/help`, `/papers`, `/scan`.
   - `/start` creates or updates user record.
   - `/help` states that the bot does not summarize, translate, or explain papers.
   - `/papers` shows an empty state if no papers exist.
   - `/scan` scans `/app/data/inbox` for PDFs and writes file records.

6. Scanner skeleton
   - Recursively scan PDFs.
   - Compute streaming SHA-256.
   - Normalize filename.
   - Set status `seen` or detect duplicate by file hash.
   - Return counts for new, duplicate, failed.

7. Tests
   - Add pytest tests for hashing.
   - Add pytest tests for duplicate detection using a temp SQLite database and temp inbox.

Done when:
- `docker compose build` succeeds.
- With a valid token, `docker compose up` starts polling.
- `/start`, `/help`, `/papers`, and `/scan` work.
- `/scan` records PDFs from `data/inbox`.
- Restarting the container keeps SQLite records under `data/db`.
```
