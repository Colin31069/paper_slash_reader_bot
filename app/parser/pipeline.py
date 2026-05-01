from __future__ import annotations

from pathlib import Path

from app.contracts.parser import ParseRequest, ParseResult


class PendingParserPipeline:
    """Phase 5 parser stub that creates metadata without extracting paper text."""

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
