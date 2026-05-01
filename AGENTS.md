# AGENTS.md

## Project Mission

Build a local-first, Dockerized Telegram bot for reading academic papers in small original-text chunks.

This project is a paper reading workflow tool. It is not an AI summarizer, translator, explainer, or research assistant. The bot imports PDF papers, extracts original text, sections, paragraphs, figures, tables, and captions, then delivers the paper through Telegram as a step-by-step reading experience.

The product must help the user keep reading the original paper with less friction.

## Hard Product Boundaries

Agents must not add these features unless explicitly requested in a later architecture update:

- AI summaries.
- AI translations.
- AI explanations.
- AI figure interpretation.
- Chinese explanations of paper content.
- DOI, arXiv, URL, crawler, or database download flows.
- OCR for scanned PDFs.
- Cross-paper knowledge base features.
- Recommendation systems.
- Web UI.
- Cloud database dependencies.

All user-facing paper content must preserve the paper's original wording.

## Core Principles

1. Local-first: runtime data stays in local Docker volumes.
2. Docker-first: the app must run through Docker Desktop or Docker CLI.
3. Original-text fidelity: never rewrite, summarize, translate, or explain paper content.
4. Telegram-first: output must fit Telegram message, caption, button, and callback limits.
5. Database-first state management: SQLite is the formal source of truth.
6. Incremental development: build a stable MVP first, then improve PDF parsing and figure handling.

## Expected MVP Stack

- Language: Python 3.12.
- Telegram framework: python-telegram-bot v22.x.
- PDF parser and renderer: PyMuPDF.
- Database: SQLite.
- Config: environment variables plus YAML config.
- Tests: pytest and pytest-asyncio where needed.
- Packaging: Dockerfile and docker-compose.yml.

## Repository Map

- `app/bot/`: Telegram command handlers, callback handlers, keyboards.
- `app/contracts/`: Shared enums, DTOs, service result objects, and interface-level contracts.
- `app/importer/`: PDF import orchestration from Telegram uploads and local inbox files.
- `app/parser/`: PDF text, layout, section, paragraph, page extraction.
- `app/chunker/`: Original-text chunk creation.
- `app/figures/`: Caption detection, figure/table matching, page rendering.
- `app/reading/`: Reading progress, sessions, bookmarks, paper status views.
- `app/storage/`: SQLite connection, schema, migrations, repositories.
- `app/scanner/`: Local inbox PDF scanning and file tracking.
- `app/config/`: Settings loading and validation.
- `app/utils/`: Hashing, filename normalization, time helpers.
- `docs/architecture/`: Engineering architecture documents.
- `docs/tasks/`: Roadmap and assignable work packages for other agents.
- `data/inbox/`: Host-mounted PDF input folder.
- `data/papers/`: Canonical imported PDF storage.
- `data/extracted/`: Rendered figure/table/page images.
- `data/db/`: SQLite database volume.
- `data/logs/`: Application logs.
- `data/manifests/`: Human-readable scan snapshots only, not source of truth.

## Documents To Read First

Start with:

1. `docs/architecture/00-overview.md`
2. `docs/architecture/01-product-boundaries.md`
3. `docs/architecture/02-system-architecture.md`
4. `docs/architecture/10-shared-contracts.md`
5. `docs/tasks/roadmap.md`
6. `docs/tasks/work-packages.md`

For implementation tasks, read the architecture document matching the module you touch.

`docs/architecture/10-shared-contracts.md` is the authoritative contract for status values, callback data, repository interfaces, parser/chunker/figure DTOs, and service result shapes. Do not invent incompatible interfaces in individual modules.

## State Management Rules

- SQLite is the only formal source of truth for files, papers, chunks, figures, user progress, bookmarks, sessions, and settings.
- JSON files may be written only as debug snapshots or human-readable scan reports.
- Do not make runtime decisions from JSON manifests if the same state exists in SQLite.
- Use file hashes, not filenames, for duplicate detection.
- User progress is per Telegram user and per paper.
- Chunks and figures belong to papers and can be shared across users.

## Telegram Rules

- Keep callback data short. Telegram callback data is limited to 1 to 64 bytes.
- Do not put filenames, JSON, long UUIDs, or long titles into callback data.
- Use compact callback forms such as `r:n:{paper_id}:{chunk_id}:{version}`.
- Use a DB-backed callback token table when compact callback data is not enough.
- Text messages must stay below Telegram message length limits.
- Captions must stay below Telegram caption length limits.
- Prefer `sendDocument` for figure/table images when preserving detail matters.
- The main reading button is a single combined action: `Mark read and next`.

## PDF Rules

- Preserve original extracted text.
- Use section, subsection, paragraph, page, and reading order metadata.
- Treat equations as part of original text in MVP.
- Scanned PDFs are unsupported in MVP and must be marked clearly.
- Double-column papers require column-aware reading-order heuristics.
- Figure/table handling must not include AI interpretation.
- If figure extraction is uncertain, fall back to page rendering or low-confidence relation metadata.

## Development Workflow For Agents

Before coding:

1. Read this file and the relevant architecture/task documents.
2. Confirm the work package boundaries.
3. Avoid touching unrelated modules.
4. Preserve existing user or agent changes.

Current MVP status: Phases 1-10 are implemented. Future agents should treat the
Docker shell, SQLite repositories, scanner/import pipeline, parser/chunker,
reading loop, figure delivery, and Phase 10 hardening as existing behavior to
preserve unless the user explicitly asks for a redesign.

While coding:

- Keep changes scoped.
- Prefer clear, boring code over clever abstractions.
- Add tests proportional to risk.
- Update architecture docs if an implementation decision changes the design.
- Do not introduce cloud services or AI pipelines.

Before handoff:

- Run relevant tests if available.
- Report files changed.
- Report what is implemented, what is stubbed, and what remains.
- Mention any local Docker or Telegram limitations encountered.

## Naming And Style

- Use English for code, comments, and project documentation.
- Keep comments short and useful.
- Use explicit module names.
- Prefer repository/service classes around database access rather than scattering SQL across handlers.
- Preserve original paper text exactly once extracted; transformations should only affect chunk boundaries and display metadata.
- Keep shared enums and DTO semantics aligned with `docs/architecture/10-shared-contracts.md`.
- Preserve Phase 10 terminal parse states: scanned-like PDFs use `unsupported_scanned`; PDFs with no readable extracted paragraphs use `failed`; readable parsed PDFs use `parsed`.
- Use shared Telegram formatting helpers for chunks and long captions so message and caption byte limits remain guarded.
