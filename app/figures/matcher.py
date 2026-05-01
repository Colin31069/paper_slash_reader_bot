"""Figure and caption matching service for Phase 9."""
from __future__ import annotations

import re
from pathlib import Path

from app.contracts.enums import AssetType, ExtractionMethod, FigureRelationType
from app.contracts.figures import (
    ChunkFigureCreate,
    FigureCreate,
    FigureMatchPlan,
    FigureMatchRequest,
)
from app.contracts.parser import ParsedCaption, ParsedPageAsset

# Minimum confidence to create a chunk-figure link.
_MIN_LINK_CONFIDENCE = 0.5

# Regex to extract the numeric label from caption strings like "Fig. 2a", "Table 3".
_LABEL_NUMBER_RE = re.compile(r"(\d+[a-z]?)", re.IGNORECASE)

# Regex patterns used when scanning chunk text for figure/table references.
_FIG_PREFIX = r"Fig(?:ure|s)?\.?\s*"
_TAB_PREFIX = r"Tables?\s*"


class FigureMatchService:
    """Match parser captions and page assets to chunk records.

    Returns a FigureMatchPlan whose links have figure_id=None.
    The caller (ImportService) resolves figure_id after DB insertion.
    """

    def match(self, request: FigureMatchRequest) -> FigureMatchPlan:
        assets_by_page = _index_assets_by_page(request.page_assets)

        figures: list[FigureCreate] = []
        for caption in request.captions:
            page_asset = _best_asset_for_caption(caption, assets_by_page)
            figures.append(
                FigureCreate(
                    paper_id=request.paper_id,
                    asset_type=caption.asset_type,
                    figure_label=caption.label,
                    page_number=caption.page_number,
                    image_path=page_asset.image_path if page_asset else None,
                    caption_text=caption.caption_text,
                    inserted_after_chunk_id=None,
                    extraction_method=(
                        page_asset.extraction_method
                        if page_asset
                        else ExtractionMethod.NONE.value
                    ),
                    confidence_score=page_asset.confidence_score if page_asset else 0.5,
                )
            )

        links = _match_figures_to_chunks(request.captions, figures, request.chunks)
        return FigureMatchPlan(figures=figures, links=links)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _index_assets_by_page(
    page_assets: list[ParsedPageAsset],
) -> dict[int, list[ParsedPageAsset]]:
    index: dict[int, list[ParsedPageAsset]] = {}
    for asset in page_assets:
        index.setdefault(asset.page_number, []).append(asset)
    return index


def _best_asset_for_caption(
    caption: ParsedCaption,
    assets_by_page: dict[int, list[ParsedPageAsset]],
) -> ParsedPageAsset | None:
    candidates = assets_by_page.get(caption.page_number, [])
    if not candidates:
        return None
    # Prefer higher confidence, break ties by page_render > others.
    return max(
        candidates,
        key=lambda a: (
            a.confidence_score,
            1 if a.extraction_method == ExtractionMethod.PAGE_RENDER.value else 0,
        ),
    )


def _extract_label_number(label: str | None) -> str | None:
    if not label:
        return None
    m = _LABEL_NUMBER_RE.search(label)
    return m.group(1) if m else None


def _match_figures_to_chunks(
    captions: list[ParsedCaption],
    figures: list[FigureCreate],
    chunks: list,  # list[ChunkRecord]
) -> list[ChunkFigureCreate]:
    links: list[ChunkFigureCreate] = []
    # Track how many figures have been linked to each chunk (for insertion_order).
    chunk_order_counter: dict[int, int] = {}

    for caption, figure in zip(captions, figures):
        label_number = _extract_label_number(caption.label)
        is_table = caption.asset_type == AssetType.TABLE.value

        best_chunk_id: int | None = None
        best_score = 0.0
        best_relation = FigureRelationType.PROXIMITY.value

        for chunk in chunks:
            score = _reference_score(
                chunk_text=chunk.original_text,
                label_number=label_number,
                is_table=is_table,
                caption_page=caption.page_number,
                chunk_page_start=chunk.page_start,
                chunk_page_end=chunk.page_end,
            )
            if score > best_score:
                best_score = score
                best_chunk_id = chunk.id
                best_relation = (
                    FigureRelationType.REFERENCED.value
                    if score >= 0.8
                    else FigureRelationType.PROXIMITY.value
                )

        if best_chunk_id is not None and best_score >= _MIN_LINK_CONFIDENCE:
            order = chunk_order_counter.get(best_chunk_id, 0)
            chunk_order_counter[best_chunk_id] = order + 1
            links.append(
                ChunkFigureCreate(
                    chunk_id=best_chunk_id,
                    figure_id=None,  # caller resolves after DB insertion
                    figure_label=caption.label,
                    relation_type=best_relation,
                    confidence_score=best_score,
                    insertion_order=order,
                )
            )

    return links


def _reference_score(
    chunk_text: str,
    label_number: str | None,
    is_table: bool,
    caption_page: int,
    chunk_page_start: int,
    chunk_page_end: int,
) -> float:
    """Score how well a chunk matches a caption (0.0–1.0)."""
    if label_number is not None:
        prefix = _TAB_PREFIX if is_table else _FIG_PREFIX
        pattern = re.compile(
            rf"\b{prefix}{re.escape(label_number)}\b",
            re.IGNORECASE,
        )
        if pattern.search(chunk_text):
            return 0.9

    # Proximity: caption page falls within or adjacent to chunk pages.
    if chunk_page_start <= caption_page <= chunk_page_end:
        return 0.6
    if (
        abs(caption_page - chunk_page_start) <= 1
        or abs(caption_page - chunk_page_end) <= 1
    ):
        return 0.4

    return 0.0
