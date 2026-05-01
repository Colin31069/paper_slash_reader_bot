from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user, get_database, get_settings
from app.scanner import InboxScanner
from app.storage.repositories import FileRepository


async def scan_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    settings = get_settings(context)
    scanner = InboxScanner(
        settings.storage.inbox_dir,
        FileRepository(get_database(context)),
        settings.storage.manifests_dir,
    )
    result = scanner.scan(write_snapshot=True)

    await update.effective_message.reply_text(
        format_reply(
            "Inbox scan complete",
            [
                f"New PDFs: {result.new_count}",
                f"Duplicates: {result.duplicate_count}",
                f"Failed: {result.failed_count}",
                f"Snapshot: {result.snapshot_path}" if result.snapshot_path else "",
                "",
                "Use /import to import newly tracked local PDFs.",
            ],
        )
    )
