from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user, get_database
from app.bot.keyboards import paper_actions_keyboard, papers_list_keyboard
from app.storage.records import PaperProgressView
from app.storage.repositories import PaperRepository


async def papers_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    papers = PaperRepository(get_database(context)).list_for_user_with_progress(user.id)
    if not papers:
        await update.effective_message.reply_text(
            format_reply(
                "No papers imported yet",
                [
                    "Put PDFs in data/inbox and run /scan.",
                    "Or send a PDF document to the bot.",
                ],
            )
        )
        return

    text = _format_papers_list(papers)
    await update.effective_message.reply_text(
        text,
        reply_markup=papers_list_keyboard(papers),
    )


def _format_papers_list(papers: list[PaperProgressView]) -> str:
    # Group by effective reading status
    reading: list[PaperProgressView] = []
    unread: list[PaperProgressView] = []
    completed: list[PaperProgressView] = []
    failed: list[PaperProgressView] = []

    for item in papers:
        parse_st = item.paper.parse_status
        if parse_st in ("failed", "unsupported_scanned"):
            failed.append(item)
        elif parse_st != "parsed":
            unread.append(item)  # pending / parsing
        elif item.reading_status == "reading":
            reading.append(item)
        elif item.reading_status == "completed":
            completed.append(item)
        else:
            unread.append(item)

    total = len(papers)
    lines = [f"Papers ({total} total)"]

    def _paper_line(item: PaperProgressView, show_progress: bool = False) -> str:
        title = item.paper.short_title
        pid = item.paper.id
        if show_progress and item.reading_status == "reading":
            total_ch = item.paper.total_chunks
            current_id = item.current_chunk_id
            if total_ch > 0 and current_id:
                # approximate chunk index from chunk_id ordering is not reliable here;
                # just show total chunks as context
                return f"  [{pid}] {title} ({total_ch} chunks)"
            return f"  [{pid}] {title}"
        return f"  [{pid}] {title}"

    if reading:
        lines.append(f"\nReading ({len(reading)}):")
        for item in reading:
            total_ch = item.paper.total_chunks
            lines.append(f"  [{item.paper.id}] {item.paper.short_title} ({total_ch} chunks)")

    if unread:
        lines.append(f"\nUnread ({len(unread)}):")
        for item in unread:
            parse_st = item.paper.parse_status
            total_ch = item.paper.total_chunks
            if parse_st == "parsed":
                lines.append(f"  [{item.paper.id}] {item.paper.short_title} ({total_ch} chunks)")
            else:
                lines.append(f"  [{item.paper.id}] {item.paper.short_title} [{parse_st}]")

    if completed:
        lines.append(f"\nCompleted ({len(completed)}):")
        for item in completed:
            lines.append(f"  [{item.paper.id}] {item.paper.short_title}")

    if failed:
        lines.append(f"\nFailed ({len(failed)}):")
        for item in failed:
            lines.append(
                f"  [{item.paper.id}] {item.paper.short_title} [{item.paper.parse_status}]"
            )

    lines.append("\nTap a button below to open a paper.")
    return "\n".join(lines)
