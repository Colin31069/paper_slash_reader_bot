from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.handlers._common import ensure_user, get_database
from app.storage.repositories import PaperRepository


async def papers_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    papers = PaperRepository(get_database(context)).list_for_user_with_progress(user.id)
    if not papers:
        await update.effective_message.reply_text(
            "No papers are imported yet.\n\n"
            "Put PDFs in data/inbox, run /scan, then import support will be added in the next phases."
        )
        return

    lines = ["Papers:"]
    for item in papers:
        status = item.reading_status or "unread"
        lines.append(f"- {item.paper.short_title} [{status}]")
    await update.effective_message.reply_text("\n".join(lines))
