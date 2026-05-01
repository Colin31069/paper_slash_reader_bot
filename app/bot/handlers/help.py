from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.handlers._common import ensure_user


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        "Local Telegram Paper Reader commands:\n\n"
        "/start - register this Telegram user\n"
        "/scan - scan /app/data/inbox for PDF files\n"
        "/papers - list imported papers\n\n"
        "Product boundary: this bot preserves original paper wording. "
        "It does not summarize, translate, explain, crawl, recommend, or interpret figures."
    )
