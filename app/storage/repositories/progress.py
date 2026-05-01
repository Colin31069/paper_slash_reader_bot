from __future__ import annotations

import json
import sqlite3
from contextlib import closing

from app.contracts import ReadingStatus, SessionStatus
from app.contracts.reading import ProgressSettingsSnapshot
from app.storage.db import Database
from app.storage.records import AdvanceResult, UserProgressRecord


class ProgressRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get_progress(self, user_id: int, paper_id: int) -> UserProgressRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute(
                "SELECT * FROM user_progress WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            ).fetchone()
        return _progress_from_row(row) if row else None

    def ensure_progress(
        self,
        user_id: int,
        paper_id: int,
        first_chunk_id: int,
        settings_snapshot: ProgressSettingsSnapshot,
        now_utc: str,
    ) -> UserProgressRecord:
        snapshot_json = json.dumps(
            {
                "chunking_mode": settings_snapshot.chunking_mode,
                "paragraphs_per_chunk": settings_snapshot.paragraphs_per_chunk,
                "target_words": settings_snapshot.target_words,
            },
            separators=(",", ":"),
        )
        with self.database.transaction() as connection:
            _stop_other_active_sessions(connection, user_id, paper_id, now_utc)
            row = connection.execute(
                "SELECT * FROM user_progress WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            ).fetchone()
            if row is None:
                cursor = connection.execute(
                    """
                    INSERT INTO user_progress (
                        user_id, paper_id, current_chunk_id, reading_status,
                        progress_version, settings_snapshot_json, started_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?)
                    """,
                    (
                        user_id,
                        paper_id,
                        first_chunk_id,
                        ReadingStatus.READING.value,
                        snapshot_json,
                        now_utc,
                        now_utc,
                    ),
                )
                row = connection.execute(
                    "SELECT * FROM user_progress WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
            else:
                status = row["reading_status"]
                if status == ReadingStatus.UNREAD.value:
                    connection.execute(
                        """
                        UPDATE user_progress
                        SET reading_status = ?, settings_snapshot_json = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            ReadingStatus.READING.value,
                            snapshot_json,
                            now_utc,
                            row["id"],
                        ),
                    )
                    row = connection.execute(
                        "SELECT * FROM user_progress WHERE id = ?",
                        (row["id"],),
                    ).fetchone()
            _create_active_session(connection, user_id, paper_id, row["current_chunk_id"], now_utc)
        return _progress_from_row(row)

    def mark_read_and_advance(
        self,
        user_id: int,
        paper_id: int,
        callback_chunk_id: int,
        callback_version: int,
        now_utc: str,
    ) -> AdvanceResult:
        with self.database.transaction() as connection:
            progress = connection.execute(
                "SELECT * FROM user_progress WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            ).fetchone()
            if progress is None:
                raise ValueError("Cannot advance reading progress before progress exists.")

            if (
                int(progress["current_chunk_id"]) != callback_chunk_id
                or int(progress["progress_version"]) != callback_version
                or progress["reading_status"] == ReadingStatus.COMPLETED.value
            ):
                return AdvanceResult(
                    status=progress["reading_status"],
                    current_chunk_id=progress["current_chunk_id"],
                    progress_version=int(progress["progress_version"]),
                    completed=progress["reading_status"] == ReadingStatus.COMPLETED.value,
                    duplicate_or_stale_callback=True,
                )

            connection.execute(
                """
                INSERT OR IGNORE INTO chunk_reads (user_id, paper_id, chunk_id, read_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, paper_id, callback_chunk_id, now_utc),
            )

            next_chunk = _next_chunk(connection, callback_chunk_id)
            next_version = int(progress["progress_version"]) + 1
            if next_chunk is None:
                connection.execute(
                    """
                    UPDATE user_progress
                    SET reading_status = ?, progress_version = ?, updated_at = ?, completed_at = ?
                    WHERE id = ?
                    """,
                    (
                        ReadingStatus.COMPLETED.value,
                        next_version,
                        now_utc,
                        now_utc,
                        progress["id"],
                    ),
                )
                connection.execute(
                    """
                    UPDATE reading_sessions
                    SET status = ?, current_chunk_id = ?, updated_at = ?, stopped_at = ?
                    WHERE user_id = ? AND paper_id = ? AND status = ?
                    """,
                    (
                        SessionStatus.COMPLETED.value,
                        callback_chunk_id,
                        now_utc,
                        now_utc,
                        user_id,
                        paper_id,
                        SessionStatus.ACTIVE.value,
                    ),
                )
                return AdvanceResult(
                    status=ReadingStatus.COMPLETED.value,
                    current_chunk_id=None,
                    progress_version=next_version,
                    completed=True,
                    duplicate_or_stale_callback=False,
                )

            connection.execute(
                """
                UPDATE user_progress
                SET current_chunk_id = ?, reading_status = ?, progress_version = ?,
                    updated_at = ?, completed_at = NULL
                WHERE id = ?
                """,
                (
                    next_chunk["id"],
                    ReadingStatus.READING.value,
                    next_version,
                    now_utc,
                    progress["id"],
                ),
            )
            connection.execute(
                """
                UPDATE reading_sessions
                SET current_chunk_id = ?, updated_at = ?
                WHERE user_id = ? AND paper_id = ? AND status = ?
                """,
                (next_chunk["id"], now_utc, user_id, paper_id, SessionStatus.ACTIVE.value),
            )
            return AdvanceResult(
                status=ReadingStatus.READING.value,
                current_chunk_id=next_chunk["id"],
                progress_version=next_version,
                completed=False,
                duplicate_or_stale_callback=False,
            )

    def reset_progress(
        self,
        user_id: int,
        paper_id: int,
        first_chunk_id: int,
        now_utc: str,
    ) -> UserProgressRecord:
        with self.database.transaction() as connection:
            connection.execute(
                "DELETE FROM chunk_reads WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            )
            _stop_other_active_sessions(connection, user_id, paper_id, now_utc)
            row = connection.execute(
                "SELECT * FROM user_progress WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            ).fetchone()
            if row is None:
                cursor = connection.execute(
                    """
                    INSERT INTO user_progress (
                        user_id, paper_id, current_chunk_id, reading_status,
                        progress_version, started_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        user_id,
                        paper_id,
                        first_chunk_id,
                        ReadingStatus.READING.value,
                        now_utc,
                        now_utc,
                    ),
                )
                progress_id = cursor.lastrowid
            else:
                progress_id = row["id"]
                connection.execute(
                    """
                    UPDATE user_progress
                    SET current_chunk_id = ?, reading_status = ?, progress_version = progress_version + 1,
                        updated_at = ?, completed_at = NULL
                    WHERE id = ?
                    """,
                    (first_chunk_id, ReadingStatus.READING.value, now_utc, progress_id),
                )
            _create_active_session(connection, user_id, paper_id, first_chunk_id, now_utc)
            refreshed = connection.execute(
                "SELECT * FROM user_progress WHERE id = ?",
                (progress_id,),
            ).fetchone()
        return _progress_from_row(refreshed)

    def get_active_session(self, user_id: int) -> UserProgressRecord | None:
        """Return the user_progress row for the paper with an active reading session."""
        with closing(self.database.read_connection()) as connection:
            row = connection.execute(
                """
                SELECT up.*
                FROM user_progress up
                INNER JOIN reading_sessions rs
                    ON rs.user_id = up.user_id AND rs.paper_id = up.paper_id
                WHERE rs.user_id = ? AND rs.status = ?
                ORDER BY rs.updated_at DESC
                LIMIT 1
                """,
                (user_id, SessionStatus.ACTIVE.value),
            ).fetchone()
        return _progress_from_row(row) if row else None

    def stop_active_session(self, user_id: int, paper_id: int, now_utc: str) -> None:
        """Mark the active reading session for this paper as stopped."""
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE reading_sessions
                SET status = ?, updated_at = ?, stopped_at = ?
                WHERE user_id = ? AND paper_id = ? AND status = ?
                """,
                (
                    SessionStatus.STOPPED.value,
                    now_utc,
                    now_utc,
                    user_id,
                    paper_id,
                    SessionStatus.ACTIVE.value,
                ),
            )

    def delete_progress(self, user_id: int, paper_id: int) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "DELETE FROM chunk_reads WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            )
            connection.execute(
                "DELETE FROM reading_sessions WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            )
            connection.execute(
                "DELETE FROM user_progress WHERE user_id = ? AND paper_id = ?",
                (user_id, paper_id),
            )


def _stop_other_active_sessions(
    connection: sqlite3.Connection,
    user_id: int,
    paper_id: int,
    now_utc: str,
) -> None:
    connection.execute(
        """
        UPDATE reading_sessions
        SET status = ?, updated_at = ?, stopped_at = ?
        WHERE user_id = ? AND paper_id != ? AND status = ?
        """,
        (SessionStatus.STOPPED.value, now_utc, now_utc, user_id, paper_id, SessionStatus.ACTIVE.value),
    )


def _create_active_session(
    connection: sqlite3.Connection,
    user_id: int,
    paper_id: int,
    current_chunk_id: int,
    now_utc: str,
) -> None:
    connection.execute(
        """
        UPDATE reading_sessions
        SET status = ?, updated_at = ?, stopped_at = ?
        WHERE user_id = ? AND paper_id = ? AND status = ?
        """,
        (SessionStatus.STOPPED.value, now_utc, now_utc, user_id, paper_id, SessionStatus.ACTIVE.value),
    )
    connection.execute(
        """
        INSERT INTO reading_sessions (
            user_id, paper_id, current_chunk_id, status, started_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, paper_id, current_chunk_id, SessionStatus.ACTIVE.value, now_utc, now_utc),
    )


def _next_chunk(connection: sqlite3.Connection, chunk_id: int) -> sqlite3.Row | None:
    current = connection.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
    if current is None:
        return None
    if current["next_chunk_id"] is not None:
        return connection.execute(
            "SELECT * FROM chunks WHERE id = ?",
            (current["next_chunk_id"],),
        ).fetchone()
    return connection.execute(
        "SELECT * FROM chunks WHERE paper_id = ? AND chunk_index = ?",
        (current["paper_id"], int(current["chunk_index"]) + 1),
    ).fetchone()


def _progress_from_row(row: sqlite3.Row) -> UserProgressRecord:
    return UserProgressRecord(
        id=int(row["id"]),
        user_id=int(row["user_id"]),
        paper_id=int(row["paper_id"]),
        current_chunk_id=int(row["current_chunk_id"]),
        reading_status=row["reading_status"],
        progress_version=int(row["progress_version"]),
        settings_snapshot_json=row["settings_snapshot_json"],
        started_at=row["started_at"],
        updated_at=row["updated_at"],
        completed_at=row["completed_at"],
    )
