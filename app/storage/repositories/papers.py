from __future__ import annotations

import sqlite3
from contextlib import closing

from app.storage.db import Database
from app.storage.records import PaperProgressView, PaperRecord


class PaperRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_paper_from_parse(
        self,
        file_id: int,
        title: str,
        short_title: str,
        authors_text: str | None,
        total_pages: int,
        parse_status: str,
        parse_warnings_json: str | None,
        now_utc: str,
    ) -> PaperRecord:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """
                INSERT INTO papers (
                    file_id, title, short_title, authors_text, total_pages, parse_status,
                    parse_warnings_json, created_at, parsed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    file_id,
                    title,
                    short_title,
                    authors_text,
                    total_pages,
                    parse_status,
                    parse_warnings_json,
                    now_utc,
                    now_utc,
                ),
            )
            row = connection.execute("SELECT * FROM papers WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _paper_from_row(row)

    def get_by_id(self, paper_id: int) -> PaperRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        return _paper_from_row(row) if row else None

    def get_by_file_id(self, file_id: int) -> PaperRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT * FROM papers WHERE file_id = ?", (file_id,)).fetchone()
        return _paper_from_row(row) if row else None

    def list_for_user_with_progress(self, user_id: int) -> list[PaperProgressView]:
        with closing(self.database.read_connection()) as connection:
            rows = connection.execute(
                """
                SELECT
                    p.*,
                    up.reading_status AS progress_reading_status,
                    up.current_chunk_id AS progress_current_chunk_id,
                    up.progress_version AS progress_version
                FROM papers p
                LEFT JOIN user_progress up
                    ON up.paper_id = p.id AND up.user_id = ?
                ORDER BY p.created_at DESC, p.id DESC
                """,
                (user_id,),
            ).fetchall()
        return [_paper_progress_from_row(row) for row in rows]

    def update_total_chunks(self, paper_id: int, total_chunks: int) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "UPDATE papers SET total_chunks = ? WHERE id = ?",
                (total_chunks, paper_id),
            )

    def mark_parse_status(
        self,
        paper_id: int,
        parse_status: str,
        parse_warnings_json: str | None,
        now_utc: str,
    ) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE papers
                SET parse_status = ?, parse_warnings_json = ?, parsed_at = ?
                WHERE id = ?
                """,
                (parse_status, parse_warnings_json, now_utc, paper_id),
            )


def _paper_from_row(row: sqlite3.Row) -> PaperRecord:
    return PaperRecord(
        id=int(row["id"]),
        file_id=int(row["file_id"]),
        title=row["title"],
        short_title=row["short_title"],
        authors_text=row["authors_text"],
        total_pages=int(row["total_pages"]),
        total_chunks=int(row["total_chunks"]),
        parse_status=row["parse_status"],
        parse_warnings_json=row["parse_warnings_json"],
        created_at=row["created_at"],
        parsed_at=row["parsed_at"],
    )


def _paper_progress_from_row(row: sqlite3.Row) -> PaperProgressView:
    return PaperProgressView(
        paper=_paper_from_row(row),
        reading_status=row["progress_reading_status"],
        current_chunk_id=row["progress_current_chunk_id"],
        progress_version=row["progress_version"],
    )
