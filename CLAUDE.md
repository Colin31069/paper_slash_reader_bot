# CLAUDE.md

This project uses `AGENTS.md` as the primary agent instruction file. Read it first.

## Claude-Specific Working Notes

- Treat this repository as an implementation handoff project. The user will likely ask multiple AI agents to build different parts.
- Current MVP status: Phases 1-10 are implemented. Prefer bug fixes, focused hardening, and parser/figure quality improvements over rebuilding completed foundations.
- Keep decisions explicit and documented.
- Do not add AI summarization, translation, interpretation, or figure understanding.
- When you implement a module, update the corresponding file under `docs/architecture/` only if the design changes.
- When you take a task, check `docs/tasks/work-packages.md` and keep your edits inside the work package boundary whenever possible.
- Treat `docs/architecture/10-shared-contracts.md` as the shared interface contract. Do not invent alternate status values, callback formats, repository method names, or parser/chunker DTO shapes without updating that file.
- If a task requires broader changes, document the reason in your final handoff.
- For Phase 10-era behavior, preserve the importer state rules: scanned-like PDFs end as `unsupported_scanned`, empty text extraction ends as `failed`, and readable text-based PDFs end as `parsed`.
- Keep Telegram output byte-safe. Use the shared formatting helpers instead of sending raw chunk or caption text directly.

## Suggested First Reading Order

1. `AGENTS.md`
2. `docs/architecture/00-overview.md`
3. `docs/architecture/10-shared-contracts.md`
4. `docs/tasks/roadmap.md`
5. `docs/tasks/work-packages.md`
6. The architecture document for the specific module being implemented.

## Handoff Format

Use this format at the end of an implementation task:

```text
Implemented:
- ...

Changed files:
- ...

Tests:
- ...

Remaining work:
- ...

Notes:
- ...
```
