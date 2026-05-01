from __future__ import annotations

from collections.abc import Iterable

from app.contracts.reading import AdvanceView, ChunkView, ProgressView
from app.storage.records import FigureRecord

# Telegram caption limit for photos and documents (bytes, UTF-8).
TELEGRAM_CAPTION_LIMIT = 1024


def format_reply(title: str, lines: Iterable[str] = ()) -> str:
    body = "\n".join(line for line in lines if line is not None)
    if not body:
        return title
    return f"{title}\n\n{body}"


def format_command_help() -> str:
    return format_reply(
        "Local Telegram Paper Reader commands",
        [
            "/start - register this Telegram user",
            "/scan - scan the local PDF inbox",
            "/import - show local files ready for import",
            "/papers - list imported papers",
            "/read - continue the active reading session",
            "/progress - show current reading progress",
            "/settings - show reading settings",
            "/help - show commands and product boundaries",
            "",
            "Boundary: this bot preserves original paper wording. "
            "It does not summarize, translate, explain, crawl, recommend, or interpret figures.",
        ],
    )


def format_not_ready(feature: str, phase: str) -> str:
    return format_reply(
        feature,
        [
            f"{feature} is wired into the Telegram command shell.",
            f"The underlying workflow is scheduled for {phase}.",
        ],
    )


def format_chunk_message(view: ChunkView) -> str:
    """Format a chunk for Telegram using the shared text chunk template."""
    lines: list[str] = []
    lines.append(f"Paper: {view.paper_short_title}")
    if view.section_title:
        lines.append(f"Section: {view.section_title}")
    if view.subsection_title:
        lines.append(f"Subsection: {view.subsection_title}")
    lines.append(f"Chunk {view.chunk_index} / {view.total_chunks}")
    page_label = (
        f"Page {view.page_start}"
        if view.page_start == view.page_end
        else f"Page {view.page_start}-{view.page_end}"
    )
    lines.append(page_label)
    lines.append("")
    lines.append(view.original_text)
    return "\n".join(lines)


def format_progress_message(view: ProgressView) -> str:
    lines: list[str] = [f"Progress: {view.paper_short_title}"]
    lines.append(f"Status: {view.reading_status}")
    if view.reading_status == "completed":
        lines.append("You have completed this paper.")
    elif view.current_chunk_index and view.total_chunks:
        lines.append(
            f"Chunk: {view.current_chunk_index} / {view.total_chunks} ({view.percent_complete}%)"
        )
    if view.current_section:
        lines.append(f"Section: {view.current_section}")
    if view.last_updated_at:
        lines.append(f"Last read: {view.last_updated_at[:10]}")
    return "\n".join(lines)


def format_advance_completed() -> str:
    return "You have finished this paper."


def format_stale_callback() -> str:
    return "This button is from an earlier state. Showing current position."


def format_figure_caption(figure: FigureRecord, paper_short_title: str) -> str:
    """Short inline caption used as Telegram document/photo caption."""
    label = figure.figure_label or "Figure"
    return f"{label}\nPaper: {paper_short_title}\nPage: {figure.page_number}"


def figure_needs_separate_caption(figure: FigureRecord, paper_short_title: str) -> bool:
    """True when the full caption text is too long to fit inline."""
    if not figure.caption_text:
        return False
    inline = format_figure_caption(figure, paper_short_title)
    full = f"{inline}\n\n{figure.caption_text}"
    return len(full.encode("utf-8")) > TELEGRAM_CAPTION_LIMIT
