from __future__ import annotations

from app.bot.formatting import TELEGRAM_MESSAGE_LIMIT, format_chunk_messages, split_telegram_text
from app.contracts.reading import ChunkView


def test_split_telegram_text_keeps_messages_within_byte_limit():
    text = "abc " * 2000

    parts = split_telegram_text(text, limit=100)

    assert len(parts) > 1
    assert "".join(parts) == text
    assert all(len(part.encode("utf-8")) <= 100 for part in parts)


def test_format_chunk_messages_splits_long_original_text():
    view = ChunkView(
        paper_id=1,
        paper_short_title="Long Paper",
        chunk_id=2,
        chunk_index=1,
        total_chunks=1,
        section_title="Introduction",
        subsection_title=None,
        page_start=1,
        page_end=1,
        original_text=("This sentence stays original. " * 220),
        progress_version=3,
        related_figures=[],
    )

    messages = format_chunk_messages(view)

    assert len(messages) > 1
    assert all(len(message.encode("utf-8")) <= TELEGRAM_MESSAGE_LIMIT for message in messages)
    assert "This sentence stays original." in messages[0]
    assert "Part 1 /" in messages[0]
