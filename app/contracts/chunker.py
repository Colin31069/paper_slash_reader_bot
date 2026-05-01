from __future__ import annotations

from dataclasses import dataclass

from app.contracts.parser import ParsedParagraph


@dataclass(frozen=True)
class ChunkRequest:
    paper_id: int
    paragraphs: list[ParsedParagraph]
    chunking_mode: str
    paragraphs_per_chunk: int | None
    target_words: int | None


@dataclass(frozen=True)
class ChunkCreate:
    paper_id: int
    chunk_index: int
    chunk_type: str
    section_title: str | None
    subsection_title: str | None
    page_start: int
    page_end: int
    original_text: str
    previous_chunk_index: int | None
    next_chunk_index: int | None
    word_count: int
    char_count: int


@dataclass(frozen=True)
class ChunkPlan:
    chunks: list[ChunkCreate]
