from __future__ import annotations

import sqlite3
from contextlib import closing

from app.contracts import FileImportStatus, ParseStatus, SourceType
from app.storage.db import Database
from app.storage.records import FileRecord


class FileRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_by_hash(self, file_hash: str) -> FileRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT * FROM files WHERE file_hash = ?", (file_hash,)).fetchone()
        return _file_from_row(row) if row else None

    def get_by_id(self, file_id: int) -> FileRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
        return _file_from_row(row) if row else None

    def create_seen_file(
        self,
        source_type: str,
        original_filename: str,
        normalized_filename: str,
        file_path: str,
        file_hash: str,
        file_size: int,
        last_seen_at: str,
        telegram_file_id: str | None = None,
        telegram_file_unique_id: str | None = None,
    ) -> FileRecord:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """
                INSERT INTO files (
                    source_type, original_filename, normalized_filename, file_path, file_hash,
                    file_size, telegram_file_id, telegram_file_unique_id, last_seen_at,
                    import_status, parse_status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_type,
                    original_filename,
                    normalized_filename,
                    file_path,
                    file_hash,
                    file_size,
                    telegram_file_id,
                    telegram_file_unique_id,
                    last_seen_at,
                    FileImportStatus.SEEN.value,
                    ParseStatus.PENDING.value,
                    last_seen_at,
                    last_seen_at,
                ),
            )
            row = connection.execute("SELECT * FROM files WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _file_from_row(row)

    def refresh_seen(self, file_id: int, file_path: str, file_size: int, now_utc: str) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE files
                SET file_path = ?, file_size = ?, last_seen_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (file_path, file_size, now_utc, now_utc, file_id),
            )

    def mark_duplicate(self, file_id: int, linked_paper_id: int | None, now_utc: str) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE files
                SET import_status = ?, linked_paper_id = ?, updated_at = ?
                WHERE id = ?
                """,
                (FileImportStatus.DUPLICATE.value, linked_paper_id, now_utc, file_id),
            )

    def mark_importing(self, file_id: int, now_utc: str) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "UPDATE files SET import_status = ?, updated_at = ? WHERE id = ?",
                (FileImportStatus.IMPORTING.value, now_utc, file_id),
            )

    def mark_imported(
        self,
        file_id: int,
        canonical_file_path: str,
        linked_paper_id: int | None,
        now_utc: str,
    ) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE files
                SET import_status = ?, file_path = ?, linked_paper_id = ?, imported_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (FileImportStatus.IMPORTED.value, canonical_file_path, linked_paper_id, now_utc, now_utc, file_id),
            )

    def mark_parse_status(
        self,
        file_id: int,
        parse_status: str,
        error_message: str | None,
        now_utc: str,
    ) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE files
                SET parse_status = ?, error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (parse_status, error_message, now_utc, file_id),
            )

    def mark_failed(self, file_id: int, error_message: str, now_utc: str) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE files
                SET import_status = ?, parse_status = ?, error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    FileImportStatus.FAILED.value,
                    ParseStatus.FAILED.value,
                    error_message,
                    now_utc,
                    file_id,
                ),
            )

    def count_all(self) -> int:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM files").fetchone()
        return int(row["count"])

    def list_local_import_candidates(self, *, limit: int = 20) -> list[FileRecord]:
        statuses = (
            FileImportStatus.SEEN.value,
            FileImportStatus.NOT_IMPORTED.value,
            FileImportStatus.FAILED.value,
        )
        placeholders = ",".join("?" for _ in statuses)
        with closing(self.database.read_connection()) as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM files
                WHERE source_type = ?
                  AND import_status IN ({placeholders})
                ORDER BY last_seen_at DESC, id DESC
                LIMIT ?
                """,
                (SourceType.LOCAL_INBOX.value, *statuses, limit),
            ).fetchall()
        return [_file_from_row(row) for row in rows]


def _file_from_row(row: sqlite3.Row) -> FileRecord:
    return FileRecord(
        id=int(row["id"]),
        source_type=row["source_type"],
        original_filename=row["original_filename"],
        normalized_filename=row["normalized_filename"],
        file_path=row["file_path"],
        file_hash=row["file_hash"],
        file_size=int(row["file_size"]),
        telegram_file_id=row["telegram_file_id"],
        telegram_file_unique_id=row["telegram_file_unique_id"],
        imported_at=row["imported_at"],
        last_seen_at=row["last_seen_at"],
        import_status=row["import_status"],
        parse_status=row["parse_status"],
        linked_paper_id=row["linked_paper_id"],
        error_message=row["error_message"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
