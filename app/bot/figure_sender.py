"""Async helper for sending figure images via Telegram."""
from __future__ import annotations

from pathlib import Path

from telegram import Message

from app.bot.formatting import (
    figure_needs_separate_caption,
    format_figure_caption,
    split_telegram_text,
)
from app.contracts.reading import ChunkView
from app.storage.records import FigureRecord


async def send_figures_for_chunk(
    message: Message,
    chunk_view: ChunkView,
    image_delivery: str,
) -> None:
    """Send any figures linked to chunk_view as Telegram documents or photos."""
    for figure in chunk_view.related_figures:
        await _send_figure(message, figure, chunk_view.paper_short_title, image_delivery)


async def _send_figure(
    message: Message,
    figure: FigureRecord,
    paper_short_title: str,
    image_delivery: str,
) -> None:
    if not figure.image_path:
        return
    image_file = Path(figure.image_path)
    if not image_file.exists():
        return

    inline_caption = format_figure_caption(figure, paper_short_title)
    needs_separate = figure_needs_separate_caption(figure, paper_short_title)

    if needs_separate or not figure.caption_text:
        send_caption = inline_caption
    else:
        send_caption = f"{inline_caption}\n\n{figure.caption_text}"

    with image_file.open("rb") as fh:
        if image_delivery == "photo":
            await message.reply_photo(photo=fh, caption=send_caption)
        else:
            await message.reply_document(document=fh, caption=send_caption)

    if needs_separate and figure.caption_text:
        for caption_message in split_telegram_text(f"Caption:\n{figure.caption_text}"):
            await message.reply_text(caption_message)
