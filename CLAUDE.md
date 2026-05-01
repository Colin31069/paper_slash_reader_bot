# CLAUDE.md

This project uses `AGENTS.md` as the primary agent instruction file. Read it first.

## Claude-Specific Working Notes

- Treat this repository as an implementation handoff project. The user will likely ask multiple AI agents to build different parts.
- Keep decisions explicit and documented.
- Do not add AI summarization, translation, interpretation, or figure understanding.
- When you implement a module, update the corresponding file under `docs/architecture/` only if the design changes.
- When you take a task, check `docs/tasks/work-packages.md` and keep your edits inside the work package boundary whenever possible.
- If a task requires broader changes, document the reason in your final handoff.

## Suggested First Reading Order

1. `AGENTS.md`
2. `docs/architecture/00-overview.md`
3. `docs/tasks/roadmap.md`
4. `docs/tasks/work-packages.md`
5. The architecture document for the specific module being implemented.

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

