# Architecture Overview

## Product Definition

Local Telegram Paper Reader is a Dockerized Telegram bot that turns academic PDF papers into a step-by-step reading flow. The bot extracts original paper text, sections, paragraphs, figures, tables, captions, and page metadata. It then sends the content to the user as small Telegram messages.

The product is a reader, not an AI assistant.

## Primary User Story

1. The user imports a PDF paper through Telegram upload or a local Docker-mounted folder.
2. The system records the file hash and avoids duplicate imports.
3. The system parses the PDF into sections, paragraphs, chunks, figures, tables, captions, and page metadata.
4. The bot sends the first original-text chunk.
5. The user presses `Mark read and next`.
6. The system records progress and sends the next chunk.
7. If the chunk references a figure or table, the bot sends the corresponding image and original caption after the text chunk.
8. The user can later resume from the saved position.

## Architecture Goals

- Keep all persistent data in local Docker volumes.
- Keep SQLite as the formal state store.
- Keep paper content faithful to the original PDF.
- Keep Telegram interactions simple and resilient.
- Keep the MVP small enough for one person and several AI agents to implement safely.

## Major Components

- Telegram bot layer.
- Shared contracts layer.
- Import service.
- Inbox scanner.
- PDF parser.
- Chunker.
- Figure and caption service.
- Reading service.
- SQLite storage layer.
- Docker runtime.

## MVP Success Criteria

- `docker compose up` starts the bot.
- `/start`, `/help`, `/scan`, `/papers`, `/import`, `/read`, `/settings`, and `/progress` are available.
- The bot can import a small PDF from Telegram.
- The bot can scan and import a PDF from `data/inbox/`.
- Imported papers are stored in SQLite with file hash tracking.
- Chunks are generated from original PDF text.
- Reading progress survives container restart.
- Figure/table images are sent after matching text chunks when possible.
