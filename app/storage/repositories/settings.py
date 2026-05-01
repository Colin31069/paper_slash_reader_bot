from __future__ import annotations

import sqlite3
from contextlib import closing

from app.contracts import ChunkingMode, ImageDelivery
from app.storage.db import Database
from app.storage.records import SettingsRecord
from app.utils.time import utc_now_iso


class SettingsRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_or_create(self, user_id: int) -> SettingsRecord:
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                now_utc = utc_now_iso()
                cursor = connection.execute(
                    """
                    INSERT INTO settings (
                        user_id, chunking_mode, paragraphs_per_chunk,
                        target_words, image_delivery, timezone, created_at, updated_at
                    )
                    VALUES (?, ?, ?, NULL, ?, 'UTC', ?, ?)
                    """,
                    (
                        user_id,
                        ChunkingMode.PARAGRAPH_COUNT.value,
                        3,
                        ImageDelivery.DOCUMENT.value,
                        now_utc,
                        now_utc,
                    ),
                )
                row = connection.execute(
                    "SELECT * FROM settings WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        return _settings_from_row(row)

    def update_chunking(
        self,
        user_id: int,
        chunking_mode: str,
        paragraphs_per_chunk: int | None,
        target_words: int | None,
    ) -> SettingsRecord:
        self.get_or_create(user_id)
        now_utc = utc_now_iso()
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE settings
                SET chunking_mode = ?, paragraphs_per_chunk = ?, target_words = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (chunking_mode, paragraphs_per_chunk, target_words, now_utc, user_id),
            )
            row = connection.execute(
                "SELECT * FROM settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return _settings_from_row(row)

    def update_image_delivery(self, user_id: int, image_delivery: str) -> SettingsRecord:
        self.get_or_create(user_id)
        now_utc = utc_now_iso()
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE settings
                SET image_delivery = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (image_delivery, now_utc, user_id),
            )
            row = connection.execute(
                "SELECT * FROM settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return _settings_from_row(row)


def _settings_from_row(row: sqlite3.Row) -> SettingsRecord:
    return SettingsRecord(
        id=int(row["id"]),
        user_id=int(row["user_id"]),
        chunking_mode=row["chunking_mode"],
        paragraphs_per_chunk=row["paragraphs_per_chunk"],
        target_words=row["target_words"],
        image_delivery=row["image_delivery"],
        timezone=row["timezone"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
