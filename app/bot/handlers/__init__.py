"""Telegram command handlers."""

from app.bot.handlers.help import help_command
from app.bot.handlers.imports import document_upload_handler, import_command
from app.bot.handlers.papers import papers_command
from app.bot.handlers.progress import progress_command
from app.bot.handlers.read import read_command
from app.bot.handlers.scan import scan_command
from app.bot.handlers.settings import settings_command
from app.bot.handlers.start import start_command

__all__ = [
    "document_upload_handler",
    "help_command",
    "import_command",
    "papers_command",
    "progress_command",
    "read_command",
    "scan_command",
    "settings_command",
    "start_command",
]
