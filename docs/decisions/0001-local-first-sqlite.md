# ADR 0001: Use SQLite As The Formal Local State Store

## Status

Accepted.

## Context

The project needs to track:

- Imported files.
- File hashes.
- Parse status.
- Papers.
- Chunks.
- Figures and captions.
- Per-user progress.
- Per-user bookmarks.
- Per-user settings.
- Reading sessions.

JSON manifests are simple, but they become fragile for relational state and concurrent callback updates.

## Decision

Use SQLite as the formal source of truth.

JSON files may be used only for debug snapshots, such as the latest inbox scan report. Runtime decisions must use SQLite.

## Consequences

Positive:

- Stable duplicate detection through unique constraints.
- Transaction-safe progress updates.
- Easier `/papers` classification queries.
- Local-first and Docker-friendly.
- Easy backup for a single-user deployment.

Negative:

- Requires migration discipline.
- NAS deployment must consider SQLite locking behavior.
- Agents must avoid spreading SQL across unrelated modules.

