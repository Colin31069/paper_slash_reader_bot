"""Compact callback parsing and dispatch for Telegram inline buttons."""

from app.bot.callbacks.dispatcher import callback_dispatcher
from app.bot.callbacks.parser import CallbackParseError, ParsedCallback, parse_callback_data

__all__ = ["CallbackParseError", "ParsedCallback", "callback_dispatcher", "parse_callback_data"]
