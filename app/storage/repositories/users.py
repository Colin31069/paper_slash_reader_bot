from __future__ import annotations

import sqlite3
from contextlib import closing

from app.storage.db import Database
from app.storage.records import UserRecord


class UserRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def upsert_from_telegram(
        self,
        telegram_user_id: int,
        username: str | None,
        first_name: str | None,
        is_allowed: bool,
        now_utc: str,
    ) -> UserRecord:
        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO users (
                    telegram_user_id, username, first_name, is_allowed, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(telegram_user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    is_allowed = excluded.is_allowed,
                    updated_at = excluded.updated_at
                """,
                (telegram_user_id, username, first_name, int(is_allowed), now_utc, now_utc),
            )
            row = connection.execute(
                "SELECT * FROM users WHERE telegram_user_id = ?",
                (telegram_user_id,),
            ).fetchone()
        return _user_from_row(row)

    def get_by_telegram_id(self, telegram_user_id: int) -> UserRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE telegram_user_id = ?",
                (telegram_user_id,),
            ).fetchone()
        return _user_from_row(row) if row else None


def _user_from_row(row: sqlite3.Row) -> UserRecord:
    return UserRecord(
        id=int(row["id"]),
        telegram_user_id=int(row["telegram_user_id"]),
        username=row["username"],
        first_name=row["first_name"],
        is_allowed=bool(row["is_allowed"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
