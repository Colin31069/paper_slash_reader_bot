from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Database:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

    def connect(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    def close(self) -> None:
        return None

    def initialize(self) -> None:
        self.connect()
        connection = self._connection()
        try:
            self._try_enable_wal(connection)
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                )
                """
            )
            applied = {
                row["version"]
                for row in connection.execute("SELECT version FROM schema_migrations").fetchall()
            }

            for migration_path in self._migration_paths():
                version = migration_path.stem
                if version in applied:
                    continue
                sql = migration_path.read_text(encoding="utf-8")
                connection.executescript(sql)
                connection.execute("INSERT INTO schema_migrations (version) VALUES (?)", (version,))
            connection.commit()
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        self.connect()
        connection = self._connection()
        try:
            connection.execute("BEGIN")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def read_connection(self) -> sqlite3.Connection:
        self.connect()
        return self._connection()

    def _connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _try_enable_wal(self, connection: sqlite3.Connection) -> None:
        try:
            connection.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass

    def _migration_paths(self) -> list[Path]:
        migrations_dir = Path(__file__).with_name("migrations")
        return sorted(path for path in migrations_dir.glob("*.sql") if path.is_file())
