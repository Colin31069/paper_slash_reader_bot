from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_not_ready
from app.bot.handlers._common import ensure_user


async def progress_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    await update.effective_message.reply_text(format_not_ready("/progress", "Phase 8"))
