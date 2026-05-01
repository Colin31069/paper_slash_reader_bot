from __future__ import annotations

from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.formatting import format_reply
from app.bot.handlers._common import ensure_user, get_database, get_settings
from app.bot.keyboards import import_files_keyboard, paper_actions_keyboard
from app.contracts import FileImportStatus, SourceType
from app.contracts.imports import ImportRequest, ImportResult
from app.importer import ImportService
from app.storage.repositories import FileRepository
from app.utils.filenames import normalize_filename


async def import_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    if user is None or update.effective_message is None:
        return

    files = FileRepository(get_database(context)).list_local_import_candidates(limit=10)
    if not files:
        await update.effective_message.reply_text(
            format_reply(
                "No local PDFs are waiting for import",
                [
                    "Put PDFs in data/inbox and run /scan.",
                    "You can also send a PDF document directly to this bot.",
                ],
            )
        )
        return

    lines = ["Local inbox files ready for import:"]
    for file_record in files:
        lines.append(
            f"- #{file_record.id} {file_record.normalized_filename} "
            f"[{file_record.import_status}, {file_record.file_size} bytes]"
        )

    await update.effective_message.reply_text(
        "\n".join(lines),
        reply_markup=import_files_keyboard(files),
    )


async def document_upload_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await ensure_user(update, context)
    message = update.effective_message
    document = message.document if message is not None else None
    if user is None or message is None or document is None:
        return

    original_filename = document.file_name or "telegram-upload.pdf"
    if not _looks_like_pdf(original_filename, document.mime_type):
        await message.reply_text("Only PDF document uploads are supported.")
        return

    settings = get_settings(context)
    upload_path = _telegram_upload_path(
        settings.storage.papers_dir,
        user.id,
        document.file_unique_id or document.file_id,
        original_filename,
    )
    upload_path.parent.mkdir(parents=True, exist_ok=True)

    telegram_file = await document.get_file()
    await telegram_file.download_to_drive(custom_path=upload_path)

    result = ImportService(get_database(context), settings).import_pdf(
        ImportRequest(
            source_type=SourceType.TELEGRAM_UPLOAD.value,
            source_path=str(upload_path),
            original_filename=original_filename,
            telegram_file_id=document.file_id,
            telegram_file_unique_id=document.file_unique_id,
            user_id=user.id,
        )
    )
    await message.reply_text(
        format_import_result(result.value)
        if result.ok and result.value is not None
        else format_reply("Import failed", [result.error.message if result.error else "Unknown error."]),
        reply_markup=paper_actions_keyboard(result.value.paper_id)
        if result.ok and result.value is not None and result.value.paper_id is not None
        else None,
    )


def _looks_like_pdf(filename: str, mime_type: str | None) -> bool:
    if Path(filename).suffix.lower() == ".pdf":
        return True
    return mime_type in {"application/pdf", "application/x-pdf"}


def _telegram_upload_path(base_dir: Path, user_id: int, file_key: str, filename: str) -> Path:
    safe_key = "".join(char if char.isalnum() or char in {"_", "-"} else "_" for char in file_key)
    return base_dir / ".uploads" / str(user_id) / f"{safe_key}-{normalize_filename(filename)}"


def format_import_result(result: ImportResult | None) -> str:
    if result is None:
        return format_reply("Import failed", ["No import result was returned."])

    lines = [
        f"File ID: {result.file_id}",
        f"Paper ID: {result.paper_id}" if result.paper_id is not None else "Paper ID: none",
        f"Import status: {result.import_status}",
        f"Parse status: {result.parse_status}",
    ]
    if result.title:
        lines.append(f"Title: {result.title}")
    if result.duplicate_of_paper_id is not None:
        lines.append(f"Duplicate of paper ID: {result.duplicate_of_paper_id}")
    if result.parse_status == "parsed":
        lines.append("Text chunks are ready. Open the paper to start reading.")
    elif result.parse_status == "unsupported_scanned":
        lines.append("This PDF looks scanned. OCR is not supported in the MVP.")
    elif result.parse_status == "failed":
        lines.append("Parsing failed. Check logs or try another text-based PDF.")
    else:
        lines.append("Parsing has not produced readable chunks yet.")
    title = "PDF import failed" if result.import_status == FileImportStatus.FAILED.value else "PDF import complete"
    return format_reply(title, lines)
