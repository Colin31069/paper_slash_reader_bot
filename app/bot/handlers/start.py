from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.handlers._common import ensure_user


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        "Local Telegram Paper Reader is ready.\n\n"
        "This bot helps you read original paper text in small chunks. "
        "It does not summarize, translate, or explain papers.\n\n"
        "Commands:\n"
        "/scan - scan the local PDF inbox\n"
        "/papers - show imported papers\n"
        "/help - show project boundaries and commands"
    )
