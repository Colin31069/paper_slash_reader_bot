# System Architecture

## Component Diagram

```mermaid
flowchart TD
  U["Telegram User"] --> B["Telegram Bot"]
  SC["Shared Contracts"]
  B --> H["Handlers and Callbacks"]
  H --> IS["Import Service"]
  H --> RS["Reading Service"]
  H --> SS["Inbox Scanner"]
  IS --> P["PDF Parser"]
  P --> C["Chunker"]
  P --> F["Figure Service"]
  C --> DB["SQLite"]
  F --> DB
  IS --> DB
  RS --> DB
  SS --> DB
  SS --> IN["data/inbox"]
  IS --> PA["data/papers"]
  F --> EX["data/extracted"]
  B --> LG["data/logs"]
  SC -.-> H
  SC -.-> IS
  SC -.-> P
  SC -.-> C
  SC -.-> F
  SC -.-> RS
```

## Runtime Flow

1. Telegram sends updates through long polling.
2. Command handlers dispatch to services.
3. Services write formal state to SQLite.
4. Imported PDF files are copied into canonical storage.
5. Parser and chunker generate persistent reading units.
6. Reading service loads chunks and updates progress.
7. Figure service sends image files or rendered page images after related chunks.

## Service Responsibilities

| Service | Responsibility |
|---|---|
| Shared contracts | Common enums, DTOs, callback grammar, result objects, and repository interface expectations |
| Bot handlers | Telegram command and message entry points |
| Callback dispatcher | Parse compact callback data and call services |
| Import service | Normalize imported files and invoke parsing pipeline |
| Scanner service | Discover PDFs in local inbox and update file tracking |
| PDF parser | Extract original text, layout blocks, pages, captions |
| Chunker | Convert paragraphs into reading chunks |
| Figure service | Extract, render, match, and send figures/tables |
| Reading service | Manage current paper, current chunk, read state, bookmarks |
| Storage repositories | Own SQL queries and transactions |

## Design Constraints

- Handlers should remain thin.
- Long-running parsing should be isolated from Telegram presentation code.
- All state changes that advance progress must be transaction-safe.
- Repeated callback clicks must be idempotent.
- The app should tolerate container restart at any point after a transaction commits.
