from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.storage.records import FigureRecord


@dataclass(frozen=True)
class ProgressSettingsSnapshot:
    chunking_mode: str
    paragraphs_per_chunk: int | None
    target_words: int | None


@dataclass(frozen=True)
class ChunkView:
    paper_id: int
    paper_short_title: str
    chunk_id: int
    chunk_index: int
    total_chunks: int
    section_title: str | None
    subsection_title: str | None
    page_start: int
    page_end: int
    original_text: str
    progress_version: int
    related_figures: list[FigureRecord]


@dataclass(frozen=True)
class AdvanceView:
    status: str
    current_chunk: ChunkView | None
    completed: bool
    duplicate_or_stale_callback: bool


@dataclass(frozen=True)
class ProgressView:
    paper_id: int
    paper_short_title: str
    reading_status: str
    current_chunk_index: int | None
    total_chunks: int
    percent_complete: int
    current_section: str | None
    last_updated_at: str | None
