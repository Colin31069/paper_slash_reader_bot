from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user
from app.bot.keyboards import main_menu_keyboard


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        format_reply(
            "Local Telegram Paper Reader is ready",
            [
                "This bot helps you read original paper text in small chunks.",
                "It does not summarize, translate, or explain papers.",
                "",
                "Use /scan, /import, /papers, /read, /progress, /settings, or /help.",
            ],
        ),
        reply_markup=main_menu_keyboard(),
    )
