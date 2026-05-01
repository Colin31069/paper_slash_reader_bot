from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.callbacks.parser import CallbackParseError, ParsedCallback, parse_callback_data
from app.bot.formatting import format_not_ready, format_reply
from app.bot.handlers._common import ensure_user, get_database, get_settings
from app.bot.handlers.imports import format_import_result
from app.bot.keyboards import paper_actions_keyboard
from app.importer import ImportService


async def callback_dispatcher(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None:
        return

    user = await ensure_user(update, context)
    if user is None:
        await query.answer("Unauthorized.", show_alert=True)
        return

    try:
        callback = parse_callback_data(query.data)
    except CallbackParseError:
        await query.answer("This button is no longer valid.", show_alert=True)
        return

    if callback.namespace == "i" and callback.action == "f":
        try:
            file_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("This import button is no longer valid.", show_alert=True)
            return

        await query.answer("Importing PDF...")
        result = ImportService(get_database(context), get_settings(context)).import_tracked_file(file_id)
        if query.message is not None:
            if result.ok and result.value is not None:
                await query.message.reply_text(
                    format_import_result(result.value),
                    reply_markup=paper_actions_keyboard(result.value.paper_id)
                    if result.value.paper_id is not None
                    else None,
                )
            else:
                await query.message.reply_text(
                    format_reply("Import failed", [result.error.message if result.error else "Unknown error."])
                )
        return

    await query.answer()
    message = _route_skeleton(callback)
    if query.message is not None:
        await query.message.reply_text(message)


def _route_skeleton(callback: ParsedCallback) -> str:
    if callback.namespace == "p":
        return _paper_action(callback)
    if callback.namespace == "r":
        return _reading_action(callback)
    if callback.namespace == "b":
        return _bookmark_action(callback)
    if callback.namespace == "i":
        return _import_action(callback)
    if callback.namespace == "s":
        return _settings_action(callback)
    if callback.namespace == "cb":
        return format_not_ready("Stored callback token", "the callback token storage package")
    return format_reply("Unknown callback", ["This action is not recognized."])


def _paper_action(callback: ParsedCallback) -> str:
    labels = {
        "l": "Paper selector",
        "o": "Paper detail",
        "s": "Start paper",
        "rs": "Restart paper",
        "rp": "Reparse paper",
        "dr": "Delete reading record",
    }
    return format_not_ready(labels.get(callback.action, "Paper action"), "the paper management and reading phases")


def _reading_action(callback: ParsedCallback) -> str:
    labels = {
        "a": "Continue reading",
        "n": "Mark read and next",
        "p": "Previous chunk",
        "g": "Current progress",
        "x": "Stop reading",
    }
    return format_not_ready(labels.get(callback.action, "Reading action"), "the reading service phase")


def _bookmark_action(callback: ParsedCallback) -> str:
    labels = {"t": "Toggle bookmark", "l": "List bookmarks"}
    return format_not_ready(labels.get(callback.action, "Bookmark action"), "the reading service phase")


def _import_action(callback: ParsedCallback) -> str:
    labels = {"l": "Import file list", "f": "Import file"}
    return format_not_ready(labels.get(callback.action, "Import action"), "the import phase")


def _settings_action(callback: ParsedCallback) -> str:
    labels = {
        "o": "Reading settings",
        "cm": "Chunking mode",
        "cv": "Chunking value",
        "id": "Image delivery",
    }
    return format_not_ready(labels.get(callback.action, "Settings action"), "the settings repository phase")
