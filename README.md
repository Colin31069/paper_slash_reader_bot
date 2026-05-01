# Local Telegram Paper Reader

A local-first, Dockerized Telegram bot for reading academic PDF papers as small original-text chunks.

This project is intentionally not an AI summarizer, translator, or paper explainer. It preserves the paper's original text and delivers it through a Telegram reading workflow.

## Current Status

Architecture and agent handoff documents are being prepared. Implementation should follow:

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
