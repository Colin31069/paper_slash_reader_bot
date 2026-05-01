# Error Handling And Testing

## Error Handling Rules

- User-facing errors should be short and actionable.
- Internal logs should contain enough detail for debugging.
- Parser failures must update `files.parse_status` and `papers.parse_status` when applicable.
- A failed import must not leave a paper marked as readable.
- Database progress updates must be transactional.

## Important Failure Modes

| Failure | Required Behavior |
|---|---|
| Duplicate PDF | Reuse existing paper record or show existing import |
| Scanned PDF | Mark `unsupported_scanned` |
| Parser crash | Mark parse failed and store error message |
| Figure crop failure | Render full page fallback |
| Telegram message too long | Split before sending |
| Caption too long | Send caption text separately |
| Callback repeated | Do not advance twice |
| Container restart | Resume from SQLite |
| Volume permission error | Log clearly and fail fast |

## Test Categories

- Unit tests for hashing and filename normalization.
- Unit tests for inbox scanning duplicate detection.
- Unit tests for callback parser.
- Unit tests for chunking modes.
- Parser fixture tests for single-column PDFs.
- Parser fixture tests for double-column PDFs.
- Figure reference regex tests.
- Integration tests for database initialization.
- Integration tests for reading progress persistence.
- Docker smoke test.

## Phase 10 Coverage

- Import tests cover scanned-like PDFs and PDFs with no readable text.
- Parser fixture tests generate small local PDFs at test time for text extraction and scanned fallback coverage.
- Telegram formatting tests verify byte-safe message splitting.
- Restart persistence is covered by reopening the SQLite database and loading saved progress.
- Docker smoke testing remains documented as a local manual check because it needs Docker Desktop or Docker CLI on the host.

## Required MVP Test Fixtures

Keep small test PDFs under `tests/fixtures/` when possible:

- Single-column PDF.
- Double-column paper.
- PDF with multiple figures.
- PDF with no figures.
- PDF with long captions.
- PDF with `Fig.` and `Table` references.

If binary fixtures are too large for the repository, document how to generate or place them locally.
