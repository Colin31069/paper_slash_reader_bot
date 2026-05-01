"""PyMuPDF text extraction and reading-order analysis."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore[assignment]

from app.contracts import ParserWarningCode
from app.contracts.enums import AssetType, ExtractionMethod
from app.contracts.parser import ParsedCaption, ParsedPageAsset, ParsedParagraph, ParserWarning


_CAPTION_RE = re.compile(
    r"^(Fig(?:ure)?\.?\s*\d+[a-z]?|Table\s*\d+[a-z]?|Equation\s*\d+|Algorithm\s*\d+)[:\.]?\s*",
    re.IGNORECASE,
)

_SECTION_NUMBER_RE = re.compile(r"^(\d+(\.\d+)*)[\s\t\.]")

_HYPHEN_BREAK_RE = re.compile(r"(\w)-\s+(\w)")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n+")


@dataclass
class _TextBlock:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    page_number: int
    avg_font_size: float
    is_bold: bool


def extract_pdf_content(
    pdf_path: str,
    scanned_min_chars_per_page: int = 50,
) -> tuple[
    list[ParsedParagraph],
    list[ParsedCaption],
    int,
    str,
    str | None,
    bool,
    list[ParserWarning],
]:
    """Extract text content from a PDF using PyMuPDF.

    Returns:
        (paragraphs, captions, total_pages, title, authors_text, is_scanned_like, warnings)
    """
    if fitz is None:
        raise ImportError("PyMuPDF is required. Install with: pip install pymupdf")

    doc = fitz.open(pdf_path)
    total_pages = doc.page_count
    warnings: list[ParserWarning] = []

    # Scanned PDF detection: check text density on first 5 pages
    sample_pages = min(total_pages, 5)
    total_chars = sum(len(doc[i].get_text("text").strip()) for i in range(sample_pages))
    avg_chars = total_chars / sample_pages if sample_pages > 0 else 0

    if avg_chars < scanned_min_chars_per_page:
        doc.close()
        warnings.append(
            ParserWarning(
                code=ParserWarningCode.POSSIBLE_SCANNED_PDF.value,
                message=f"Low text density ({avg_chars:.0f} avg chars/page). PDF may be scanned.",
            )
        )
        return [], [], total_pages, _stem_from_path(pdf_path), None, True, warnings

    # Extract all text blocks from all pages
    all_blocks: list[_TextBlock] = []
    page_widths: dict[int, float] = {}
    for page_index in range(total_pages):
        page = doc[page_index]
        page_num = page_index + 1
        page_widths[page_num] = page.rect.width
        all_blocks.extend(_extract_blocks_from_page(page, page_num))

    doc.close()

    if not all_blocks:
        warnings.append(
            ParserWarning(
                code=ParserWarningCode.LOW_TEXT_DENSITY.value,
                message="No text blocks extracted from PDF.",
            )
        )
        return [], [], total_pages, _stem_from_path(pdf_path), None, False, warnings

    # Body font size is the median across all spans
    all_font_sizes = [b.avg_font_size for b in all_blocks if b.avg_font_size > 0]
    body_font_size = _median(all_font_sizes) if all_font_sizes else 10.0

    # Detect double-column layout per page
    page_is_two_column: dict[int, bool] = {}
    for page_num in range(1, total_pages + 1):
        page_blocks = [b for b in all_blocks if b.page_number == page_num]
        width = page_widths.get(page_num, 595.0)
        page_is_two_column[page_num] = _is_two_column(page_blocks, width)

    if any(page_is_two_column.values()):
        warnings.append(
            ParserWarning(
                code=ParserWarningCode.POSSIBLE_TWO_COLUMN_ORDER_UNCERTAIN.value,
                message="Double-column layout detected; reading order may be approximate.",
            )
        )

    # Sort blocks per page in reading order
    ordered_blocks: list[_TextBlock] = []
    for page_num in range(1, total_pages + 1):
        page_blocks = [b for b in all_blocks if b.page_number == page_num]
        width = page_widths.get(page_num, 595.0)
        is_two_col = page_is_two_column.get(page_num, False)
        ordered_blocks.extend(_sort_blocks(page_blocks, width, is_two_col))

    # Classify blocks into paragraphs and captions
    paragraphs: list[ParsedParagraph] = []
    captions: list[ParsedCaption] = []
    current_section: str | None = None
    current_subsection: str | None = None
    para_idx = 0
    cap_idx = 0

    for block in ordered_blocks:
        text = block.text.strip()
        if not text:
            continue

        if _is_caption_block(text):
            label, asset_type, cap_text = _parse_caption(text)
            captions.append(
                ParsedCaption(
                    caption_index=cap_idx + 1,
                    label=label,
                    asset_type=asset_type,
                    caption_text=cap_text,
                    page_number=block.page_number,
                    bbox_json=json.dumps(
                        [block.x0, block.y0, block.x1, block.y1],
                        separators=(",", ":"),
                    ),
                    confidence_score=0.85,
                )
            )
            cap_idx += 1
            continue

        heading_level = _heading_level(text, block, body_font_size)
        if heading_level == 1:
            current_section = _clean_heading(text)
            current_subsection = None
            continue
        if heading_level == 2:
            current_subsection = _clean_heading(text)
            continue

        paragraphs.append(
            ParsedParagraph(
                paragraph_index=para_idx + 1,
                text=_normalize_paragraph(text),
                page_start=block.page_number,
                page_end=block.page_number,
                section_title=current_section,
                subsection_title=current_subsection,
                bbox_json=json.dumps(
                    [block.x0, block.y0, block.x1, block.y1],
                    separators=(",", ":"),
                ),
                reading_order=para_idx + 1,
            )
        )
        para_idx += 1

    # Title: largest font block in the upper half of page 1
    page1_blocks = [b for b in all_blocks if b.page_number == 1]
    title = _detect_title(page1_blocks, body_font_size) or _stem_from_path(pdf_path)

    return paragraphs, captions, total_pages, title, None, False, warnings


def _extract_blocks_from_page(page: "fitz.Page", page_num: int) -> list[_TextBlock]:
    """Extract text blocks from a single page with font metadata."""
    raw = page.get_text("dict")
    blocks: list[_TextBlock] = []
    for raw_block in raw.get("blocks", []):
        if raw_block.get("type") != 0:  # 0 = text block
            continue
        lines = raw_block.get("lines", [])
        text_parts: list[str] = []
        font_sizes: list[float] = []
        is_bold = False

        for line in lines:
            for span in line.get("spans", []):
                span_text = span.get("text", "")
                if span_text.strip():
                    text_parts.append(span_text)
                size = span.get("size", 0.0)
                if size > 0:
                    font_sizes.append(float(size))
                if span.get("flags", 0) & 16:  # bold flag in PyMuPDF
                    is_bold = True

        text = " ".join(text_parts).strip()
        if not text:
            continue

        bbox = raw_block.get("bbox", [0, 0, 0, 0])
        avg_size = sum(font_sizes) / len(font_sizes) if font_sizes else 0.0
        blocks.append(
            _TextBlock(
                text=text,
                x0=float(bbox[0]),
                y0=float(bbox[1]),
                x1=float(bbox[2]),
                y1=float(bbox[3]),
                page_number=page_num,
                avg_font_size=avg_size,
                is_bold=is_bold,
            )
        )
    return blocks


def _is_two_column(blocks: list[_TextBlock], page_width: float) -> bool:
    """Heuristic: detect if a page uses a two-column layout."""
    if len(blocks) < 4:
        return False
    midpoint = page_width / 2
    margin = page_width * 0.1
    left_count = sum(1 for b in blocks if b.x1 < midpoint - margin)
    right_count = sum(1 for b in blocks if b.x0 > midpoint + margin)
    return left_count >= 2 and right_count >= 2


def _sort_blocks(
    blocks: list[_TextBlock],
    page_width: float,
    is_two_column: bool,
) -> list[_TextBlock]:
    """Sort blocks in reading order (top-to-bottom, or left-column then right-column)."""
    if not blocks:
        return []
    if not is_two_column:
        return sorted(blocks, key=lambda b: (round(b.y0), b.x0))

    midpoint = page_width / 2
    left = sorted(
        (b for b in blocks if b.x0 < midpoint),
        key=lambda b: (round(b.y0), b.x0),
    )
    right = sorted(
        (b for b in blocks if b.x0 >= midpoint),
        key=lambda b: (round(b.y0), b.x0),
    )
    return left + right


def _detect_title(page1_blocks: list[_TextBlock], body_font_size: float) -> str | None:
    """Find the title on page 1: largest font block in the upper portion."""
    if not page1_blocks:
        return None
    max_y = max(b.y1 for b in page1_blocks)
    upper = [b for b in page1_blocks if b.y0 < max_y * 0.5]
    candidates = upper if upper else page1_blocks
    best = max(candidates, key=lambda b: b.avg_font_size)
    if best.avg_font_size <= body_font_size * 1.05:
        return None
    return _normalize_paragraph(best.text)


def _heading_level(text: str, block: _TextBlock, body_font_size: float) -> int:
    """Detect if text is a section heading. Returns: 0=paragraph, 1=section, 2=subsection."""
    stripped = text.strip()
    if not stripped or len(stripped) > 120:
        return 0

    is_larger = block.avg_font_size > body_font_size * 1.1

    # Numbered section headings: "1 Introduction" or "2.1 Method"
    match = _SECTION_NUMBER_RE.match(stripped)
    if match:
        number = match.group(1)
        return 2 if "." in number else 1

    # Bold or larger-font short text matching known heading words
    words = stripped.split()
    if len(words) <= 8 and (block.is_bold or is_larger):
        _KNOWN_HEADINGS = {
            "abstract", "introduction", "background", "method", "methods",
            "methodology", "related work", "related works", "results",
            "discussion", "conclusion", "conclusions", "references",
            "acknowledgement", "acknowledgements", "acknowledgment",
            "appendix", "evaluation", "experiments", "approach",
            "overview", "motivation", "contributions", "future work",
        }
        first_word = words[0].lower().rstrip(".")
        if first_word in _KNOWN_HEADINGS:
            return 1

    return 0


def _is_caption_block(text: str) -> bool:
    return bool(_CAPTION_RE.match(text.strip()))


def _parse_caption(text: str) -> tuple[str | None, str, str]:
    """Parse a caption block into (label, asset_type, full_caption_text)."""
    match = _CAPTION_RE.match(text.strip())
    if not match:
        return None, "unknown", text
    label = match.group(1).strip()
    label_lower = label.lower()
    if "fig" in label_lower:
        asset_type = "figure"
    elif "table" in label_lower:
        asset_type = "table"
    else:
        asset_type = "unknown"
    return label, asset_type, text


def _clean_heading(text: str) -> str:
    return " ".join(text.split())


def _normalize_paragraph(text: str) -> str:
    """Normalize whitespace; repair common PDF hyphenated line-breaks."""
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)
    text = _MULTI_SPACE_RE.sub(" ", text)
    text = _MULTI_NEWLINE_RE.sub(" ", text)
    return text.strip()


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    sv = sorted(values)
    mid = len(sv) // 2
    return (sv[mid - 1] + sv[mid]) / 2 if len(sv) % 2 == 0 else sv[mid]


def _stem_from_path(pdf_path: str) -> str:
    stem = Path(pdf_path).stem.strip()
    return stem or "Untitled paper"


def render_caption_pages(
    pdf_path: str,
    captions: list[ParsedCaption],
    output_dir: str,
    file_hash: str,
    render_dpi: int,
) -> list[ParsedPageAsset]:
    """Render each page that contains a caption as a PNG in output_dir."""
    if fitz is None or not captions:
        return []

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    pages_to_render = sorted({c.page_number for c in captions})
    assets: list[ParsedPageAsset] = []

    doc = fitz.open(pdf_path)
    try:
        for asset_idx, page_num in enumerate(pages_to_render, start=1):
            page_idx = page_num - 1
            if page_idx < 0 or page_idx >= doc.page_count:
                continue

            image_filename = f"{file_hash[:16]}_p{page_num:04d}.png"
            image_path = output_path / image_filename

            if not image_path.exists():
                page = doc[page_idx]
                mat = fitz.Matrix(render_dpi / 72.0, render_dpi / 72.0)
                pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
                pix.save(str(image_path))

            assets.append(
                ParsedPageAsset(
                    asset_index=asset_idx,
                    asset_type=AssetType.PAGE.value,
                    page_number=page_num,
                    image_path=str(image_path),
                    bbox_json=None,
                    extraction_method=ExtractionMethod.PAGE_RENDER.value,
                    confidence_score=0.9,
                )
            )
    finally:
        doc.close()

    return assets
