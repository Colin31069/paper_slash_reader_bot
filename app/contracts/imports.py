from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ImportRequest:
    source_type: str
    source_path: str
    original_filename: str
    telegram_file_id: str | None
    telegram_file_unique_id: str | None
    user_id: int | None


@dataclass(frozen=True)
class ImportResult:
    file_id: int
    paper_id: int | None
    file_hash: str
    import_status: str
    parse_status: str
    title: str | None
    total_chunks: int | None
    total_figures: int | None
    duplicate_of_paper_id: int | None
