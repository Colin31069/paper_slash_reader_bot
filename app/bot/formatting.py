from __future__ import annotations

from collections.abc import Iterable

from app.contracts.reading import AdvanceView, ChunkView, ProgressView
from app.storage.records import FigureRecord

# Telegram text message limit is 4096 UTF-8 bytes.
TELEGRAM_MESSAGE_LIMIT = 4096
# Telegram caption limit for photos and documents (bytes, UTF-8).
TELEGRAM_CAPTION_LIMIT = 1024
_SAFE_TEXT_PAYLOAD_BYTES = 3400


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
    return _format_chunk_message(view)


def format_chunk_messages(view: ChunkView) -> list[str]:
    """Format a chunk into Telegram-safe text messages."""
    full_message = _format_chunk_message(view)
    if _byte_len(full_message) <= TELEGRAM_MESSAGE_LIMIT:
        return [full_message]

    text_parts = split_telegram_text(view.original_text, limit=_SAFE_TEXT_PAYLOAD_BYTES)
    total_parts = len(text_parts)
    messages: list[str] = []
    for index, text_part in enumerate(text_parts, start=1):
        part_label = f"Part {index} / {total_parts}"
        message = _format_chunk_message(view, text=text_part, part_label=part_label)
        if _byte_len(message) > TELEGRAM_MESSAGE_LIMIT:
            # Re-split with the exact remaining budget for unusually long metadata.
            header = _format_chunk_header(view, part_label=part_label)
            budget = TELEGRAM_MESSAGE_LIMIT - _byte_len(header) - 2
            for sub_part in split_telegram_text(text_part, limit=max(1, budget)):
                messages.append(f"{header}\n\n{sub_part}")
        else:
            messages.append(message)
    return messages


def split_telegram_text(text: str, *, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Split text into UTF-8 byte-safe chunks without dropping characters."""
    if limit <= 0:
        raise ValueError("limit must be positive")
    if _byte_len(text) <= limit:
        return [text]

    chunks: list[str] = []
    current: list[str] = []
    current_bytes = 0
    last_break_index: int | None = None

    for char in text:
        char_bytes = _byte_len(char)
        if current and current_bytes + char_bytes > limit:
            if last_break_index is not None and last_break_index > 0:
                split_at = last_break_index
                chunks.append("".join(current[:split_at]))
                current = current[split_at:]
                current_bytes = _byte_len("".join(current))
            else:
                chunks.append("".join(current))
                current = []
                current_bytes = 0
            last_break_index = _last_break_index(current)

        current.append(char)
        current_bytes += char_bytes
        if char.isspace():
            last_break_index = len(current)

    if current:
        chunks.append("".join(current))
    return chunks


def _format_chunk_message(
    view: ChunkView,
    *,
    text: str | None = None,
    part_label: str | None = None,
) -> str:
    lines = _format_chunk_header(view, part_label=part_label).splitlines()
    lines.append("")
    lines.append(view.original_text if text is None else text)
    return "\n".join(lines)


def _format_chunk_header(view: ChunkView, *, part_label: str | None = None) -> str:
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
    if part_label:
        lines.append(part_label)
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


def _byte_len(text: str) -> int:
    return len(text.encode("utf-8"))


def _last_break_index(chars: list[str]) -> int | None:
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isspace():
            return index + 1
    return None
