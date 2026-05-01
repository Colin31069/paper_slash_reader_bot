"""Telegram command handlers."""

from app.bot.handlers.help import help_command
from app.bot.handlers.papers import papers_command
from app.bot.handlers.scan import scan_command
from app.bot.handlers.start import start_command

__all__ = ["help_command", "papers_command", "scan_command", "start_command"]
