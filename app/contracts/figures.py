from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.contracts.parser import ParsedCaption, ParsedPageAsset

if TYPE_CHECKING:
    from app.storage.records import ChunkRecord


@dataclass(frozen=True)
class FigureMatchRequest:
    paper_id: int
    chunks: list[ChunkRecord]
    captions: list[ParsedCaption]
    page_assets: list[ParsedPageAsset]
    output_dir: str


@dataclass(frozen=True)
class FigureCreate:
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
class ChunkFigureCreate:
    chunk_id: int
    figure_id: int | None
    figure_label: str | None
    relation_type: str
    confidence_score: float
    insertion_order: int


@dataclass(frozen=True)
class FigureMatchPlan:
    figures: list[FigureCreate]
    links: list[ChunkFigureCreate]
