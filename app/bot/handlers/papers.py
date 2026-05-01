from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user, get_database
from app.bot.keyboards import paper_actions_keyboard
from app.storage.repositories import PaperRepository


async def papers_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    papers = PaperRepository(get_database(context)).list_for_user_with_progress(user.id)
    if not papers:
        await update.effective_message.reply_text(
            format_reply(
                "No papers are imported yet",
                [
                    "Put PDFs in data/inbox and run /scan.",
                    "Use /import to import a tracked local PDF, or send a PDF document to the bot.",
                ],
            )
        )
        return

    lines = ["Papers:"]
    for item in papers:
        status = item.reading_status or "unread"
        parse_status = item.paper.parse_status
        chunks = item.paper.total_chunks
        lines.append(f"- {item.paper.id}. {item.paper.short_title} [{status}, {parse_status}, {chunks} chunks]")

    first_paper_id = papers[0].paper.id
    await update.effective_message.reply_text(
        "\n".join(lines),
        reply_markup=paper_actions_keyboard(first_paper_id),
    )
