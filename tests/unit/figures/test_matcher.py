"""Unit tests for FigureMatchService."""
from __future__ import annotations

import pytest

from app.contracts.enums import AssetType, ExtractionMethod, FigureRelationType
from app.contracts.figures import FigureMatchRequest
from app.contracts.parser import ParsedCaption, ParsedPageAsset
from app.figures.matcher import FigureMatchService, _extract_label_number, _reference_score


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _caption(
    index: int = 1,
    label: str | None = "Fig. 1",
    asset_type: str = AssetType.FIGURE.value,
    page: int = 3,
    caption_text: str = "Fig. 1. Example figure.",
) -> ParsedCaption:
    return ParsedCaption(
        caption_index=index,
        label=label,
        asset_type=asset_type,
        caption_text=caption_text,
        page_number=page,
        bbox_json=None,
        confidence_score=0.85,
    )


def _page_asset(page: int = 3, path: str = "/data/extracted/abc_p0003.png") -> ParsedPageAsset:
    return ParsedPageAsset(
        asset_index=1,
        asset_type=AssetType.PAGE.value,
        page_number=page,
        image_path=path,
        bbox_json=None,
        extraction_method=ExtractionMethod.PAGE_RENDER.value,
        confidence_score=0.9,
    )


class _FakeChunk:
    """Minimal ChunkRecord-like object for testing."""

    def __init__(
        self,
        chunk_id: int,
        text: str,
        page_start: int = 3,
        page_end: int = 3,
    ) -> None:
        self.id = chunk_id
        self.original_text = text
        self.page_start = page_start
        self.page_end = page_end


# ---------------------------------------------------------------------------
# _extract_label_number
# ---------------------------------------------------------------------------


def test_extract_label_number_figure():
    assert _extract_label_number("Fig. 2") == "2"


def test_extract_label_number_figure_with_suffix():
    assert _extract_label_number("Figure 3a") == "3a"


def test_extract_label_number_table():
    assert _extract_label_number("Table 10") == "10"


def test_extract_label_number_none():
    assert _extract_label_number(None) is None


def test_extract_label_number_no_digits():
    assert _extract_label_number("Figure") is None


# ---------------------------------------------------------------------------
# _reference_score
# ---------------------------------------------------------------------------


def test_score_exact_text_reference():
    score = _reference_score(
        chunk_text="As shown in Fig. 1, the results …",
        label_number="1",
        is_table=False,
        caption_page=3,
        chunk_page_start=3,
        chunk_page_end=3,
    )
    assert score >= 0.8


def test_score_figure_plural_reference():
    score = _reference_score(
        chunk_text="See Figs. 2 and 3 for details.",
        label_number="2",
        is_table=False,
        caption_page=5,
        chunk_page_start=4,
        chunk_page_end=5,
    )
    assert score >= 0.8


def test_score_table_reference():
    score = _reference_score(
        chunk_text="Results are summarised in Table 1.",
        label_number="1",
        is_table=True,
        caption_page=2,
        chunk_page_start=2,
        chunk_page_end=2,
    )
    assert score >= 0.8


def test_score_proximity_same_page():
    score = _reference_score(
        chunk_text="Lorem ipsum without any figure mention.",
        label_number="5",
        is_table=False,
        caption_page=4,
        chunk_page_start=4,
        chunk_page_end=4,
    )
    assert 0.5 <= score < 0.8


def test_score_proximity_adjacent_page():
    score = _reference_score(
        chunk_text="No reference here.",
        label_number="5",
        is_table=False,
        caption_page=4,
        chunk_page_start=5,
        chunk_page_end=5,
    )
    assert 0.0 < score < 0.6


def test_score_no_match():
    score = _reference_score(
        chunk_text="Completely unrelated text on page 10.",
        label_number="2",
        is_table=False,
        caption_page=3,
        chunk_page_start=10,
        chunk_page_end=10,
    )
    assert score == 0.0


# ---------------------------------------------------------------------------
# FigureMatchService.match
# ---------------------------------------------------------------------------


def _make_request(
    captions: list[ParsedCaption],
    page_assets: list[ParsedPageAsset],
    chunks: list[_FakeChunk],
    paper_id: int = 1,
) -> FigureMatchRequest:
    return FigureMatchRequest(
        paper_id=paper_id,
        chunks=chunks,  # type: ignore[arg-type]
        captions=captions,
        page_assets=page_assets,
        output_dir="/data/extracted",
    )


def test_match_creates_figure_for_each_caption():
    caps = [_caption(1, "Fig. 1", page=3), _caption(2, "Fig. 2", page=5)]
    assets = [_page_asset(3, "/img/p3.png"), _page_asset(5, "/img/p5.png")]
    chunks = [_FakeChunk(10, "See Fig. 1.", 3, 3), _FakeChunk(11, "See Fig. 2.", 5, 5)]

    plan = FigureMatchService().match(_make_request(caps, assets, chunks))

    assert len(plan.figures) == 2
    assert plan.figures[0].figure_label == "Fig. 1"
    assert plan.figures[0].image_path == "/img/p3.png"
    assert plan.figures[1].figure_label == "Fig. 2"
    assert plan.figures[1].image_path == "/img/p5.png"


def test_match_links_figure_to_referencing_chunk():
    caps = [_caption(1, "Fig. 1", page=3)]
    assets = [_page_asset(3)]
    chunks = [
        _FakeChunk(10, "See Fig. 1 for details.", 3, 3),
        _FakeChunk(11, "Other text on page 4.", 4, 4),
    ]

    plan = FigureMatchService().match(_make_request(caps, assets, chunks))

    assert len(plan.links) == 1
    assert plan.links[0].chunk_id == 10
    assert plan.links[0].figure_label == "Fig. 1"
    assert plan.links[0].relation_type == FigureRelationType.REFERENCED.value
    assert plan.links[0].figure_id is None  # resolved by caller


def test_match_falls_back_to_proximity_when_no_text_reference():
    caps = [_caption(1, "Fig. 3", page=7)]
    assets = [_page_asset(7)]
    chunks = [
        _FakeChunk(20, "No mention of figure here.", 7, 7),
        _FakeChunk(21, "Far away chunk on page 20.", 20, 20),
    ]

    plan = FigureMatchService().match(_make_request(caps, assets, chunks))

    assert len(plan.links) == 1
    assert plan.links[0].chunk_id == 20
    assert plan.links[0].relation_type == FigureRelationType.PROXIMITY.value


def test_match_no_link_when_no_chunk_is_close_enough():
    caps = [_caption(1, "Fig. 1", page=3)]
    assets = []
    chunks = [_FakeChunk(30, "Far away text.", 50, 52)]

    plan = FigureMatchService().match(_make_request(caps, assets, chunks))

    assert len(plan.links) == 0


def test_match_no_page_asset_gives_none_image_path():
    caps = [_caption(1, "Table 2", asset_type=AssetType.TABLE.value, page=4)]
    chunks = [_FakeChunk(40, "See Table 2.", 4, 4)]

    plan = FigureMatchService().match(_make_request(caps, [], chunks))

    assert len(plan.figures) == 1
    assert plan.figures[0].image_path is None
    assert plan.figures[0].extraction_method == ExtractionMethod.NONE.value


def test_match_insertion_order_for_multiple_figures_on_same_chunk():
    caps = [
        _caption(1, "Fig. 1", page=3),
        _caption(2, "Fig. 2", page=3),
    ]
    assets = [_page_asset(3, "/img/p3.png")]
    chunks = [_FakeChunk(50, "See Fig. 1 and Fig. 2.", 3, 3)]

    plan = FigureMatchService().match(_make_request(caps, assets, chunks))

    linked = sorted(plan.links, key=lambda l: l.insertion_order)
    assert len(linked) == 2
    assert linked[0].insertion_order == 0
    assert linked[1].insertion_order == 1
