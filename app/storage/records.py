from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UserRecord:
    id: int
    telegram_user_id: int
    username: str | None
    first_name: str | None
    is_allowed: bool
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class FileRecord:
    id: int
    source_type: str
    original_filename: str
    normalized_filename: str
    file_path: str
    file_hash: str
    file_size: int
    telegram_file_id: str | None
    telegram_file_unique_id: str | None
    imported_at: str | None
    last_seen_at: str
    import_status: str
    parse_status: str
    linked_paper_id: int | None
    error_message: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PaperRecord:
    id: int
    file_id: int
    title: str
    short_title: str
    authors_text: str | None
    total_pages: int
    total_chunks: int
    parse_status: str
    parse_warnings_json: str | None
    created_at: str
    parsed_at: str | None


@dataclass(frozen=True)
class ChunkRecord:
    id: int
    paper_id: int
    chunk_index: int
    chunk_type: str
    section_title: str | None
    subsection_title: str | None
    page_start: int
    page_end: int
    original_text: str
    previous_chunk_id: int | None
    next_chunk_id: int | None
    word_count: int
    char_count: int


@dataclass(frozen=True)
class FigureRecord:
    id: int
    paper_id: int
    asset_type: str
    figure_label: str | None
    page_number: int
    image_path: str | None
    caption_text: str | None
    inserted_after_chunk_id: int | None
    extraction_method: str
    confidence_score: float


@dataclass(frozen=True)
class PaperProgressView:
    paper: PaperRecord
    reading_status: str | None
    current_chunk_id: int | None
    progress_version: int | None


@dataclass(frozen=True)
class UserProgressRecord:
    id: int
    user_id: int
    paper_id: int
    current_chunk_id: int
    reading_status: str
    progress_version: int
    settings_snapshot_json: str | None
    started_at: str
    updated_at: str
    completed_at: str | None


@dataclass(frozen=True)
class AdvanceResult:
    status: str
    current_chunk_id: int | None
    progress_version: int
    completed: bool
    duplicate_or_stale_callback: bool


@dataclass(frozen=True)
class BookmarkRecord:
    id: int
    user_id: int
    paper_id: int
    chunk_id: int
    created_at: str


@dataclass(frozen=True)
class BookmarkToggleResult:
    bookmarked: bool
    bookmark: BookmarkRecord | None


@dataclass(frozen=True)
class SettingsRecord:
    id: int
    user_id: int
    chunking_mode: str
    paragraphs_per_chunk: int | None
    target_words: int | None
    image_delivery: str
    timezone: str
    created_at: str
    updated_at: str
