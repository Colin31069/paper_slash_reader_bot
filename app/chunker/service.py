"""Chunker service: groups parsed paragraphs into Telegram-sized chunks."""
from __future__ import annotations

import re

from app.contracts import ChunkType
from app.contracts.chunker import ChunkCreate, ChunkPlan, ChunkRequest
from app.contracts.parser import ParsedParagraph


# Safe Telegram message body limit (4096 - ~300 for header metadata)
_SAFE_CHUNK_MAX = 3700

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

_REFERENCE_KEYWORDS = {"reference", "references", "bibliography"}
_APPENDIX_KEYWORDS = {"appendix"}
_FRONT_MATTER_KEYWORDS = {"abstract"}


class ChunkerService:
    def build_chunks(self, request: ChunkRequest) -> ChunkPlan:
        if not request.paragraphs:
            return ChunkPlan(chunks=[])

        if request.chunking_mode == "target_words":
            target = request.target_words or 300
            groups = _group_target_words(request.paragraphs, target)
        else:
            per_chunk = request.paragraphs_per_chunk or 2
            groups = _group_paragraph_count(request.paragraphs, per_chunk)

        # Expand groups whose combined text exceeds the Telegram safe limit
        segments: list[tuple[str, ParsedParagraph, str]] = []
        for group in groups:
            combined = "\n\n".join(p.text for p in group)
            base_type = _chunk_type_for_section(group[0].section_title)
            if len(combined) <= _SAFE_CHUNK_MAX:
                segments.append((combined, group[0], base_type))
            else:
                for piece in _split_long_text(combined, _SAFE_CHUNK_MAX):
                    segments.append((piece, group[0], ChunkType.LONG_PARAGRAPH_SPLIT.value))

        total = len(segments)
        chunks: list[ChunkCreate] = []
        for i, (text, para, chunk_type) in enumerate(segments):
            idx = i + 1
            chunks.append(
                ChunkCreate(
                    paper_id=request.paper_id,
                    chunk_index=idx,
                    chunk_type=chunk_type,
                    section_title=para.section_title,
                    subsection_title=para.subsection_title,
                    page_start=para.page_start,
                    page_end=para.page_end,
                    original_text=text,
                    previous_chunk_index=i if i > 0 else None,
                    next_chunk_index=i + 2 if i < total - 1 else None,
                    word_count=len(text.split()),
                    char_count=len(text),
                )
            )
        return ChunkPlan(chunks=chunks)


def _group_paragraph_count(
    paragraphs: list[ParsedParagraph],
    per_chunk: int,
) -> list[list[ParsedParagraph]]:
    """Group N paragraphs per chunk, resetting at section boundaries."""
    groups: list[list[ParsedParagraph]] = []
    current: list[ParsedParagraph] = []
    last_section: str | None = None

    for para in paragraphs:
        section_changed = para.section_title != last_section
        if current and (len(current) >= per_chunk or section_changed):
            groups.append(current)
            current = []
        current.append(para)
        last_section = para.section_title

    if current:
        groups.append(current)
    return groups


def _group_target_words(
    paragraphs: list[ParsedParagraph],
    target_words: int,
) -> list[list[ParsedParagraph]]:
    """Accumulate paragraphs until near target word count, reset at section boundaries."""
    groups: list[list[ParsedParagraph]] = []
    current: list[ParsedParagraph] = []
    current_words = 0
    last_section: str | None = None

    for para in paragraphs:
        section_changed = para.section_title != last_section
        para_words = len(para.text.split())

        if current and (section_changed or current_words + para_words > int(target_words * 1.3)):
            groups.append(current)
            current = []
            current_words = 0

        current.append(para)
        current_words += para_words
        last_section = para.section_title

        if current_words >= target_words and not section_changed:
            groups.append(current)
            current = []
            current_words = 0

    if current:
        groups.append(current)
    return groups


def _split_long_text(text: str, max_chars: int) -> list[str]:
    """Split text exceeding max_chars at sentence boundaries."""
    if len(text) <= max_chars:
        return [text]

    sentences = _SENTENCE_SPLIT_RE.split(text)
    pieces: list[str] = []
    current = ""

    for sentence in sentences:
        candidate = (current + " " + sentence).strip() if current else sentence
        if current and len(candidate) > max_chars:
            pieces.append(current.strip())
            current = sentence
        else:
            current = candidate

    if current:
        pieces.append(current.strip())

    # Hard split as final fallback for oversized sentences
    result: list[str] = []
    for piece in pieces:
        while len(piece) > max_chars:
            result.append(piece[:max_chars])
            piece = piece[max_chars:]
        if piece:
            result.append(piece)

    return result or [text[:max_chars]]


def _chunk_type_for_section(section_title: str | None) -> str:
    if not section_title:
        return ChunkType.TEXT.value
    lower = section_title.lower().strip().lstrip("0123456789. ")
    if any(lower.startswith(kw) for kw in _REFERENCE_KEYWORDS):
        return ChunkType.REFERENCES.value
    if any(lower.startswith(kw) for kw in _APPENDIX_KEYWORDS):
        return ChunkType.APPENDIX.value
    if any(lower.startswith(kw) for kw in _FRONT_MATTER_KEYWORDS):
        return ChunkType.FRONT_MATTER.value
    return ChunkType.TEXT.value
