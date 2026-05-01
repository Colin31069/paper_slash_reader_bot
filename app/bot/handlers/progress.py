from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_progress_message, format_reply
from app.bot.handlers._common import ensure_user, get_database
from app.reading import ReadingService
from app.storage.repositories import ProgressRepository


async def progress_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    db = get_database(context)
    active = ProgressRepository(db).get_active_session(user.id)
    if active is None:
        await update.effective_message.reply_text(
            format_reply(
                "No active session",
                ["Use /papers to select a paper and start reading."],
            )
        )
        return

    result = ReadingService(db).get_progress_view(user.id, active.paper_id)
    if not result.ok or result.value is None:
        await update.effective_message.reply_text(
            format_reply(
                "Progress unavailable",
                [result.error.message if result.error else "Unknown error."],
            )
        )
        return

    await update.effective_message.reply_text(format_progress_message(result.value))
