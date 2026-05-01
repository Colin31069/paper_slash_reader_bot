from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParseRequest:
    file_id: int
    paper_id: int | None
    pdf_path: str
    original_filename: str
    file_hash: str
    output_dir: str
    render_dpi: int


@dataclass(frozen=True)
class ParsedParagraph:
    paragraph_index: int
    text: str
    page_start: int
    page_end: int
    section_title: str | None
    subsection_title: str | None
    bbox_json: str | None
    reading_order: int


@dataclass(frozen=True)
class ParsedCaption:
    caption_index: int
    label: str | None
    asset_type: str
    caption_text: str
    page_number: int
    bbox_json: str | None
    confidence_score: float


@dataclass(frozen=True)
class ParsedPageAsset:
    asset_index: int
    asset_type: str
    page_number: int
    image_path: str | None
    bbox_json: str | None
    extraction_method: str
    confidence_score: float


@dataclass(frozen=True)
class ParserWarning:
    code: str
    message: str
    page_number: int | None = None
    details: dict[str, object] | None = None


@dataclass(frozen=True)
class ParseResult:
    title: str
    short_title: str
    authors_text: str | None
    total_pages: int
    paragraphs: list[ParsedParagraph]
    captions: list[ParsedCaption]
    page_assets: list[ParsedPageAsset]
    warnings: list[ParserWarning]
    is_scanned_like: bool
