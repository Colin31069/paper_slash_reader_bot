from __future__ import annotations

import sqlite3
from contextlib import closing

from app.storage.db import Database
from app.storage.records import BookmarkRecord, BookmarkToggleResult


class BookmarkRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def toggle_bookmark(
        self,
        user_id: int,
        paper_id: int,
        chunk_id: int,
        now_utc: str,
    ) -> BookmarkToggleResult:
        with self.database.transaction() as connection:
            existing = connection.execute(
                "SELECT * FROM bookmarks WHERE user_id = ? AND chunk_id = ?",
                (user_id, chunk_id),
            ).fetchone()
            if existing is not None:
                connection.execute("DELETE FROM bookmarks WHERE id = ?", (existing["id"],))
                return BookmarkToggleResult(bookmarked=False, bookmark=None)

            cursor = connection.execute(
                """
                INSERT INTO bookmarks (user_id, paper_id, chunk_id, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, paper_id, chunk_id, now_utc),
            )
            row = connection.execute(
                "SELECT * FROM bookmarks WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return BookmarkToggleResult(bookmarked=True, bookmark=_bookmark_from_row(row))

    def list_for_paper(self, user_id: int, paper_id: int) -> list[BookmarkRecord]:
        with closing(self.database.read_connection()) as connection:
            rows = connection.execute(
                """
                SELECT b.*
                FROM bookmarks b
                JOIN chunks c ON c.id = b.chunk_id
                WHERE b.user_id = ? AND b.paper_id = ?
                ORDER BY c.chunk_index, b.id
                """,
                (user_id, paper_id),
            ).fetchall()
        return [_bookmark_from_row(row) for row in rows]


def _bookmark_from_row(row: sqlite3.Row) -> BookmarkRecord:
    return BookmarkRecord(
        id=int(row["id"]),
        user_id=int(row["user_id"]),
        paper_id=int(row["paper_id"]),
        chunk_id=int(row["chunk_id"]),
        created_at=row["created_at"],
    )
