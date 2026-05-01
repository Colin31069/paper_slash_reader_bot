"""PDF parsing pipeline."""
from __future__ import annotations

from pathlib import Path

from app.contracts.parser import ParseRequest, ParseResult


class ParserPipeline:
    """Real PDF parser using PyMuPDF (Phase 6+)."""

    def __init__(self, scanned_min_chars_per_page: int = 50) -> None:
        self.scanned_min_chars_per_page = scanned_min_chars_per_page

    def parse(self, request: ParseRequest) -> ParseResult:
        from app.parser.extractor import extract_pdf_content, render_caption_pages

        paragraphs, captions, total_pages, title, authors, is_scanned, warnings = (
            extract_pdf_content(
                pdf_path=request.pdf_path,
                scanned_min_chars_per_page=self.scanned_min_chars_per_page,
            )
        )

        page_assets = []
        if not is_scanned and captions and request.output_dir:
            try:
                page_assets = render_caption_pages(
                    pdf_path=request.pdf_path,
                    captions=captions,
                    output_dir=request.output_dir,
                    file_hash=request.file_hash,
                    render_dpi=request.render_dpi,
                )
            except Exception:
                # Rendering failures must not abort text parsing.
                pass

        return ParseResult(
            title=title,
            short_title=_short_title(title),
            authors_text=authors,
            total_pages=total_pages,
            paragraphs=paragraphs,
            captions=captions,
            page_assets=page_assets,
            warnings=warnings,
            is_scanned_like=is_scanned,
        )


class PendingParserPipeline:
    """Phase 5 parser stub: derives metadata from filename only."""

    def parse(self, request: ParseRequest) -> ParseResult:
        title = _title_from_filename(request.original_filename)
        return ParseResult(
            title=title,
            short_title=_short_title(title),
            authors_text=None,
            total_pages=0,
            paragraphs=[],
            captions=[],
            page_assets=[],
            warnings=[],
            is_scanned_like=False,
        )


def _title_from_filename(filename: str) -> str:
    stem = Path(filename).stem.strip()
    return stem or "Untitled paper"


def _short_title(title: str, *, max_length: int = 80) -> str:
    stripped = " ".join(title.split())
    if len(stripped) <= max_length:
        return stripped
    return stripped[: max_length - 1].rstrip() + "..."
