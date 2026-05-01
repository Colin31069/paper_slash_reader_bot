from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user, get_settings
from app.bot.keyboards import settings_keyboard


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    settings = get_settings(context)
    await update.effective_message.reply_text(
        format_reply(
            "Reading settings",
            [
                f"Default chunking mode: {settings.reading.default_chunking_mode}",
                f"Default target words: {settings.reading.default_target_words}",
                f"Default paragraphs per chunk: {settings.reading.default_paragraphs_per_chunk}",
                f"Default image delivery: {settings.telegram.default_image_delivery}",
                "",
                "Setting updates are wired into the command shell; persistence is scheduled for the storage and reading phases.",
            ],
        ),
        reply_markup=settings_keyboard(),
    )
