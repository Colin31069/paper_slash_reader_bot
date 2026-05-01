from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.callbacks.parser import CallbackParseError, ParsedCallback, parse_callback_data
from app.bot.formatting import (
    format_advance_completed,
    format_chunk_message,
    format_not_ready,
    format_progress_message,
    format_reply,
    format_stale_callback,
)
from app.bot.handlers._common import ensure_user, get_database, get_settings
from app.bot.handlers.imports import format_import_result
from app.bot.handlers.papers import _format_papers_list
from app.bot.keyboards import paper_actions_keyboard, papers_list_keyboard, reading_keyboard, settings_keyboard
from app.importer import ImportService
from app.reading import ReadingService
from app.storage.repositories import BookmarkRepository, PaperRepository, SettingsRepository
from app.utils.time import utc_now_iso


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

    db = get_database(context)
    settings = get_settings(context)
    now = utc_now_iso()

    # ------------------------------------------------------------------
    # Import namespace
    # ------------------------------------------------------------------
    if callback.namespace == "i" and callback.action == "f":
        try:
            file_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid import button.", show_alert=True)
            return
        await query.answer("Importing PDF...")
        result = ImportService(db, settings).import_tracked_file(file_id)
        if query.message is None:
            return
        if result.ok and result.value is not None:
            await query.message.reply_text(
                format_import_result(result.value),
                reply_markup=(
                    paper_actions_keyboard(result.value.paper_id)
                    if result.value.paper_id is not None
                    else None
                ),
            )
        else:
            await query.message.reply_text(
                format_reply(
                    "Import failed",
                    [result.error.message if result.error else "Unknown error."],
                )
            )
        return

    # ------------------------------------------------------------------
    # Paper namespace
    # ------------------------------------------------------------------
    if callback.namespace == "p":
        await _handle_paper_callback(query, callback, user.id, db, settings, now)
        return

    # ------------------------------------------------------------------
    # Reading namespace
    # ------------------------------------------------------------------
    if callback.namespace == "r":
        await _handle_reading_callback(query, callback, user.id, db, now)
        return

    # ------------------------------------------------------------------
    # Bookmark namespace
    # ------------------------------------------------------------------
    if callback.namespace == "b":
        await _handle_bookmark_callback(query, callback, user.id, db, now)
        return

    # ------------------------------------------------------------------
    # Settings namespace
    # ------------------------------------------------------------------
    if callback.namespace == "s":
        await _handle_settings_callback(query, callback, user.id, db)
        return

    if callback.namespace == "cb":
        await query.answer()
        if query.message:
            await query.message.reply_text(
                format_not_ready("Stored callback token", "the callback token storage package")
            )
        return

    await query.answer()
    if query.message:
        await query.message.reply_text(
            format_reply("Unknown callback", ["This action is not recognized."])
        )


# ------------------------------------------------------------------
# Paper action handlers
# ------------------------------------------------------------------

async def _handle_paper_callback(query, callback: ParsedCallback, user_id, db, settings, now):
    action = callback.action

    if action == "l":
        # Paper list (same as /papers command)
        await query.answer()
        if query.message is None:
            return
        papers = PaperRepository(db).list_for_user_with_progress(user_id)
        if not papers:
            await query.message.reply_text(
                format_reply(
                    "No papers imported yet",
                    ["Put PDFs in data/inbox and run /scan, or send a PDF to the bot."],
                )
            )
        else:
            await query.message.reply_text(
                _format_papers_list(papers),
                reply_markup=papers_list_keyboard(papers),
            )
        return

    if action == "o":
        # Paper detail view
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid paper ID.", show_alert=True)
            return
        paper = PaperRepository(db).get_by_id(paper_id)
        if paper is None:
            await query.answer("Paper not found.", show_alert=True)
            return
        await query.answer()
        detail = _format_paper_detail(paper)
        if query.message:
            await query.message.reply_text(detail, reply_markup=paper_actions_keyboard(paper_id))
        return

    if action == "s":
        # Start or resume reading
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid paper ID.", show_alert=True)
            return
        await query.answer("Starting...")
        result = ReadingService(db).start_or_resume(user_id, paper_id, now)
        if query.message is None:
            return
        if result.ok and result.value is not None:
            chunk_view = result.value
            await query.message.reply_text(
                format_chunk_message(chunk_view),
                reply_markup=reading_keyboard(
                    chunk_view.paper_id,
                    chunk_view.chunk_id,
                    chunk_view.progress_version,
                ),
            )
        else:
            await query.message.reply_text(
                format_reply(
                    "Cannot start reading",
                    [result.error.message if result.error else "Unknown error."],
                )
            )
        return

    if action == "rs":
        # Restart reading from the beginning
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid paper ID.", show_alert=True)
            return
        await query.answer("Restarting...")
        result = ReadingService(db).restart_paper(user_id, paper_id, now)
        if query.message is None:
            return
        if result.ok and result.value is not None:
            chunk_view = result.value
            await query.message.reply_text(
                format_chunk_message(chunk_view),
                reply_markup=reading_keyboard(
                    chunk_view.paper_id,
                    chunk_view.chunk_id,
                    chunk_view.progress_version,
                ),
            )
        else:
            await query.message.reply_text(
                format_reply(
                    "Cannot restart",
                    [result.error.message if result.error else "Unknown error."],
                )
            )
        return

    if action == "rp":
        # Reparse paper
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid paper ID.", show_alert=True)
            return
        await query.answer("Reparsing...")
        result = ImportService(db, settings).reparse_paper(paper_id)
        if query.message is None:
            return
        if result.ok and result.value is not None:
            v = result.value
            msg = format_reply(
                "Reparse complete",
                [
                    f"Title: {v.title or '(unknown)'}",
                    f"Chunks: {v.total_chunks or 0}",
                    f"Status: {v.parse_status}",
                ],
            )
        else:
            msg = format_reply(
                "Reparse failed",
                [result.error.message if result.error else "Unknown error."],
            )
        await query.message.reply_text(msg, reply_markup=paper_actions_keyboard(paper_id))
        return

    if action == "dr":
        # Delete reading record
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid paper ID.", show_alert=True)
            return
        await query.answer("Reading record deleted.")
        ReadingService(db).delete_reading_record(user_id, paper_id)
        if query.message:
            await query.message.reply_text(
                format_reply("Reading record deleted", ["Your progress for this paper has been reset."]),
                reply_markup=paper_actions_keyboard(paper_id),
            )
        return

    # Unhandled paper actions
    await query.answer()
    if query.message:
        await query.message.reply_text(
            format_not_ready(f"Paper action '{action}'", "a future phase")
        )


# ------------------------------------------------------------------
# Reading action handlers
# ------------------------------------------------------------------

async def _handle_reading_callback(query, callback: ParsedCallback, user_id, db, now):
    action = callback.action

    if action == "n":
        # Mark read and next
        try:
            paper_id = callback.int_arg(0)
            chunk_id = callback.int_arg(1)
            version = callback.int_arg(2)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        await query.answer()
        result = ReadingService(db).mark_read_and_next(user_id, paper_id, chunk_id, version, now)
        if query.message is None:
            return
        if not result.ok or result.value is None:
            await query.message.reply_text(
                format_reply("Error", [result.error.message if result.error else "Unknown error."])
            )
            return
        view = result.value
        if view.completed:
            await query.message.reply_text(format_advance_completed())
            return
        if view.duplicate_or_stale_callback:
            await query.message.reply_text(format_stale_callback())
        if view.current_chunk is not None:
            await query.message.reply_text(
                format_chunk_message(view.current_chunk),
                reply_markup=reading_keyboard(
                    view.current_chunk.paper_id,
                    view.current_chunk.chunk_id,
                    view.current_chunk.progress_version,
                ),
            )
        return

    if action == "p":
        # Previous chunk
        try:
            paper_id = callback.int_arg(0)
            chunk_id = callback.int_arg(1)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        await query.answer()
        result = ReadingService(db).previous_chunk(user_id, paper_id, chunk_id)
        if query.message is None:
            return
        if not result.ok or result.value is None:
            await query.message.reply_text(
                format_reply("No previous chunk", [result.error.message if result.error else ""])
            )
            return
        chunk_view = result.value
        await query.message.reply_text(
            format_chunk_message(chunk_view),
            reply_markup=reading_keyboard(
                chunk_view.paper_id,
                chunk_view.chunk_id,
                chunk_view.progress_version,
            ),
        )
        return

    if action == "g":
        # Show progress
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        await query.answer()
        result = ReadingService(db).get_progress_view(user_id, paper_id)
        if query.message is None:
            return
        if not result.ok or result.value is None:
            await query.message.reply_text(
                format_reply("Error", [result.error.message if result.error else ""])
            )
            return
        await query.message.reply_text(format_progress_message(result.value))
        return

    if action == "x":
        # Stop reading (stop active session)
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        await query.answer("Session stopped.")
        ReadingService(db).stop_session(user_id, paper_id, now)
        if query.message:
            await query.message.reply_text(
                format_reply("Reading paused", ["Use /papers or tap Start to resume."]),
                reply_markup=paper_actions_keyboard(paper_id),
            )
        return

    if action == "a":
        # Continue reading (latest active session)
        await query.answer()
        result = ReadingService(db).resume_active_session(user_id, now)
        if query.message is None:
            return
        if not result.ok or result.value is None:
            await query.message.reply_text(
                format_reply("No active session", ["Use /papers to select a paper."])
            )
            return
        chunk_view = result.value
        await query.message.reply_text(
            format_chunk_message(chunk_view),
            reply_markup=reading_keyboard(
                chunk_view.paper_id,
                chunk_view.chunk_id,
                chunk_view.progress_version,
            ),
        )
        return

    await query.answer()
    if query.message:
        await query.message.reply_text(
            format_not_ready(f"Reading action '{action}'", "a future phase")
        )


# ------------------------------------------------------------------
# Bookmark handlers
# ------------------------------------------------------------------

async def _handle_bookmark_callback(query, callback: ParsedCallback, user_id, db, now):
    action = callback.action

    if action == "t":
        try:
            chunk_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        # Need paper_id for bookmark; look it up from chunk
        from app.storage.repositories import ChunkRepository
        chunk = ChunkRepository(db).get_by_id(chunk_id)
        if chunk is None:
            await query.answer("Chunk not found.", show_alert=True)
            return
        result = BookmarkRepository(db).toggle_bookmark(user_id, chunk.paper_id, chunk_id, now)
        if result.bookmarked:
            await query.answer("Bookmarked.")
        else:
            await query.answer("Bookmark removed.")
        return

    if action == "l":
        try:
            paper_id = callback.int_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        await query.answer()
        bookmarks = BookmarkRepository(db).list_for_paper(user_id, paper_id)
        if query.message is None:
            return
        if not bookmarks:
            await query.message.reply_text(format_reply("Bookmarks", ["No bookmarks for this paper."]))
            return
        lines = [f"Bookmarks ({len(bookmarks)}):"]
        for bm in bookmarks:
            lines.append(f"  Chunk {bm.chunk_id} — {bm.created_at[:10]}")
        await query.message.reply_text("\n".join(lines))
        return

    await query.answer()


# ------------------------------------------------------------------
# Settings handlers
# ------------------------------------------------------------------

async def _handle_settings_callback(query, callback: ParsedCallback, user_id, db):
    action = callback.action

    if action == "o":
        await query.answer()
        settings_record = SettingsRepository(db).get_or_create(user_id)
        if query.message:
            await query.message.reply_text(
                _format_settings(settings_record),
                reply_markup=settings_keyboard(),
            )
        return

    if action == "cm":
        # Set chunking mode: s:cm:pc or s:cm:tw
        try:
            mode_code = callback.str_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        _MODE_MAP = {"pc": "paragraph_count", "tw": "target_words"}
        mode = _MODE_MAP.get(mode_code)
        if mode is None:
            await query.answer("Unknown mode.", show_alert=True)
            return
        await query.answer(f"Chunking mode set to {mode}.")
        SettingsRepository(db).update_chunking(
            user_id=user_id,
            chunking_mode=mode,
            paragraphs_per_chunk=None,
            target_words=None,
        )
        return

    if action == "id":
        # Set image delivery: s:id:doc or s:id:ph
        try:
            delivery_code = callback.str_arg(0)
        except CallbackParseError:
            await query.answer("Invalid callback.", show_alert=True)
            return
        _DELIVERY_MAP = {"doc": "document", "ph": "photo"}
        delivery = _DELIVERY_MAP.get(delivery_code)
        if delivery is None:
            await query.answer("Unknown delivery mode.", show_alert=True)
            return
        await query.answer(f"Image delivery set to {delivery}.")
        SettingsRepository(db).update_image_delivery(user_id, delivery)
        return

    await query.answer()


# ------------------------------------------------------------------
# Formatting helpers
# ------------------------------------------------------------------

def _format_paper_detail(paper) -> str:
    lines = [f"Paper #{paper.id}: {paper.title}"]
    if paper.authors_text:
        lines.append(f"Authors: {paper.authors_text}")
    lines.append(f"Pages: {paper.total_pages}")
    lines.append(f"Chunks: {paper.total_chunks}")
    lines.append(f"Parse status: {paper.parse_status}")
    return "\n".join(lines)


def _format_settings(settings_record) -> str:
    lines = ["Reading settings:"]
    lines.append(f"Chunking mode: {settings_record.chunking_mode}")
    if settings_record.chunking_mode == "paragraph_count":
        lines.append(f"Paragraphs per chunk: {settings_record.paragraphs_per_chunk}")
    else:
        lines.append(f"Target words: {settings_record.target_words}")
    lines.append(f"Image delivery: {settings_record.image_delivery}")
    return "\n".join(lines)
