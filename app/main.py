from __future__ import annotations

import logging
import sys

from telegram.ext import Application, CommandHandler
from telegram.ext import CallbackQueryHandler, MessageHandler, filters

from app.bot.callbacks import callback_dispatcher
from app.bot.handlers import (
    document_upload_handler,
    help_command,
    import_command,
    papers_command,
    progress_command,
    read_command,
    scan_command,
    settings_command,
    start_command,
)
from app.config import SettingsError, load_settings
from app.storage import Database


def main() -> None:
    try:
        settings = load_settings(require_token=True)
    except SettingsError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    logging.basicConfig(
        level=getattr(logging, settings.app.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    database = Database(settings.storage.database_path)
    database.initialize()

    application = Application.builder().token(settings.telegram.bot_token or "").build()
    application.bot_data["settings"] = settings
    application.bot_data["database"] = database
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("papers", papers_command))
    application.add_handler(CommandHandler("scan", scan_command))
    application.add_handler(CommandHandler("import", import_command))
    application.add_handler(CommandHandler("read", read_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("progress", progress_command))
    application.add_handler(CallbackQueryHandler(callback_dispatcher))
    application.add_handler(MessageHandler(filters.Document.ALL, document_upload_handler))

    logging.getLogger(__name__).info("Starting Telegram long polling.")
    application.run_polling(close_loop=False)


if __name__ == "__main__":
    main()
