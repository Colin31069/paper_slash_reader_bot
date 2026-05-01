from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from app.storage.records import FileRecord, PaperProgressView


MAX_CALLBACK_BYTES = 64


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Select paper", callback_data=_callback("p:l")),
                InlineKeyboardButton("Import files", callback_data=_callback("i:l")),
            ],
            [
                InlineKeyboardButton("Continue reading", callback_data=_callback("r:a")),
                InlineKeyboardButton("Reading settings", callback_data=_callback("s:o")),
            ],
        ]
    )


def papers_list_keyboard(papers: list[PaperProgressView]) -> InlineKeyboardMarkup:
    """One button per paper showing its short title, opening the paper detail view."""
    rows = []
    for item in papers:
        label = item.paper.short_title[:30]
        rows.append(
            [InlineKeyboardButton(label, callback_data=_callback(f"p:o:{item.paper.id}"))]
        )
    return InlineKeyboardMarkup(rows)


def paper_actions_keyboard(paper_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Start / Resume", callback_data=_callback(f"p:s:{paper_id}"))],
            [
                InlineKeyboardButton("Progress", callback_data=_callback(f"r:g:{paper_id}")),
                InlineKeyboardButton("Reparse", callback_data=_callback(f"p:rp:{paper_id}")),
            ],
            [
                InlineKeyboardButton("Restart", callback_data=_callback(f"p:rs:{paper_id}")),
                InlineKeyboardButton("Delete record", callback_data=_callback(f"p:dr:{paper_id}")),
            ],
        ]
    )


def reading_keyboard(paper_id: int, chunk_id: int, progress_version: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Mark read and next",
                    callback_data=_callback(f"r:n:{paper_id}:{chunk_id}:{progress_version}"),
                )
            ],
            [
                InlineKeyboardButton(
                    "Previous chunk", callback_data=_callback(f"r:p:{paper_id}:{chunk_id}")
                ),
                InlineKeyboardButton("Bookmark", callback_data=_callback(f"b:t:{chunk_id}")),
            ],
            [
                InlineKeyboardButton(
                    "Progress", callback_data=_callback(f"r:g:{paper_id}")
                ),
                InlineKeyboardButton(
                    "Stop reading", callback_data=_callback(f"r:x:{paper_id}")
                ),
            ],
        ]
    )


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Paragraph chunks", callback_data=_callback("s:cm:pc")),
                InlineKeyboardButton("Word target", callback_data=_callback("s:cm:tw")),
            ],
            [
                InlineKeyboardButton("Images as documents", callback_data=_callback("s:id:doc")),
                InlineKeyboardButton("Images as photos", callback_data=_callback("s:id:ph")),
            ],
        ]
    )


def import_file_keyboard(file_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("Import file", callback_data=_callback(f"i:f:{file_id}"))]]
    )


def import_files_keyboard(files: list[FileRecord]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"Import #{f.id}", callback_data=_callback(f"i:f:{f.id}"))]
            for f in files
        ]
    )


def _callback(callback_data: str) -> str:
    if len(callback_data.encode("ascii")) > MAX_CALLBACK_BYTES:
        raise ValueError(f"Callback data is too long: {callback_data}")
    return callback_data
