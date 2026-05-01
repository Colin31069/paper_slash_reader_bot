from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.figure_sender import send_figures_for_chunk
from app.bot.formatting import format_chunk_messages, format_reply
from app.bot.handlers._common import ensure_user, get_database
from app.bot.keyboards import reading_keyboard
from app.reading import ReadingService
from app.storage.repositories import SettingsRepository
from app.utils.time import utc_now_iso


async def read_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    db = get_database(context)
    now = utc_now_iso()
    result = ReadingService(db).resume_active_session(user.id, now)
    if not result.ok or result.value is None:
        await update.effective_message.reply_text(
            format_reply(
                "No active session",
                ["Use /papers to select a paper and start reading."],
            )
        )
        return

    chunk_view = result.value
    chunk_messages = format_chunk_messages(chunk_view)
    for index, chunk_message in enumerate(chunk_messages):
        is_last = index == len(chunk_messages) - 1
        await update.effective_message.reply_text(
            chunk_message,
            reply_markup=(
                reading_keyboard(
                    chunk_view.paper_id,
                    chunk_view.chunk_id,
                    chunk_view.progress_version,
                )
                if is_last
                else None
            ),
        )
    if chunk_view.related_figures:
        settings = SettingsRepository(db).get_or_create(user.id)
        await send_figures_for_chunk(update.effective_message, chunk_view, settings.image_delivery)
