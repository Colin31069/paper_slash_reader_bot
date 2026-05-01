from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.handlers._common import ensure_user, get_database, get_settings
from app.scanner import InboxScanner
from app.storage.repositories import FileRepository


async def scan_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    settings = get_settings(context)
    scanner = InboxScanner(settings.storage.inbox_dir, FileRepository(get_database(context)))
    result = scanner.scan()

    await update.effective_message.reply_text(
        "Inbox scan complete.\n\n"
        f"New PDFs: {result.new_count}\n"
        f"Duplicates: {result.duplicate_count}\n"
        f"Failed: {result.failed_count}\n\n"
        "Phase 1 records files only; importing and parsing come later."
    )
