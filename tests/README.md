# Tests

Expected test groups:

- `tests/unit/`
- `tests/integration/`
- `tests/fixtures/`

Do not require a real Telegram token for unit tests.

Phase 10 coverage includes generated parser PDF fixtures, import terminal states
for scanned/empty-text PDFs, Telegram message splitting, and SQLite restart
persistence. Docker smoke checks are documented in the project README because
they require the host Docker runtime.
