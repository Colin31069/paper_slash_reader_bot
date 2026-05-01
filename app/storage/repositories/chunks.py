from __future__ import annotations

import sqlite3
from contextlib import closing

from app.contracts.chunker import ChunkCreate
from app.storage.db import Database
from app.storage.records import ChunkRecord


class ChunkRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def replace_chunks_for_paper(
        self,
        paper_id: int,
        chunks: list[ChunkCreate],
    ) -> list[ChunkRecord]:
        with self.database.transaction() as connection:
            connection.execute("DELETE FROM chunks WHERE paper_id = ?", (paper_id,))

            chunk_ids_by_index: dict[int, int] = {}
            for chunk in sorted(chunks, key=lambda item: item.chunk_index):
                cursor = connection.execute(
                    """
                    INSERT INTO chunks (
                        paper_id, chunk_index, chunk_type, section_title, subsection_title,
                        page_start, page_end, original_text, word_count, char_count
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        chunk.chunk_index,
                        chunk.chunk_type,
                        chunk.section_title,
                        chunk.subsection_title,
                        chunk.page_start,
                        chunk.page_end,
                        chunk.original_text,
                        chunk.word_count,
                        chunk.char_count,
                    ),
                )
                chunk_ids_by_index[chunk.chunk_index] = int(cursor.lastrowid)

            for chunk in chunks:
                previous_chunk_id = (
                    chunk_ids_by_index.get(chunk.previous_chunk_index)
                    if chunk.previous_chunk_index is not None
                    else None
                )
                next_chunk_id = (
                    chunk_ids_by_index.get(chunk.next_chunk_index)
                    if chunk.next_chunk_index is not None
                    else None
                )
                connection.execute(
                    """
                    UPDATE chunks
                    SET previous_chunk_id = ?, next_chunk_id = ?
                    WHERE id = ?
                    """,
                    (
                        previous_chunk_id,
                        next_chunk_id,
                        chunk_ids_by_index[chunk.chunk_index],
                    ),
                )

            rows = connection.execute(
                "SELECT * FROM chunks WHERE paper_id = ? ORDER BY chunk_index",
                (paper_id,),
            ).fetchall()
        return [_chunk_from_row(row) for row in rows]

    def get_by_id(self, chunk_id: int) -> ChunkRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        return _chunk_from_row(row) if row else None

    def get_by_index(self, paper_id: int, chunk_index: int) -> ChunkRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute(
                "SELECT * FROM chunks WHERE paper_id = ? AND chunk_index = ?",
                (paper_id, chunk_index),
            ).fetchone()
        return _chunk_from_row(row) if row else None

    def get_first_chunk(self, paper_id: int) -> ChunkRecord | None:
        with closing(self.database.read_connection()) as connection:
            row = connection.execute(
                "SELECT * FROM chunks WHERE paper_id = ? ORDER BY chunk_index LIMIT 1",
                (paper_id,),
            ).fetchone()
        return _chunk_from_row(row) if row else None

    def get_next_chunk(self, chunk_id: int) -> ChunkRecord | None:
        with closing(self.database.read_connection()) as connection:
            current = connection.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
            if current is None:
                return None
            row = _linked_or_adjacent_chunk(connection, current, "next")
        return _chunk_from_row(row) if row else None

    def get_previous_chunk(self, chunk_id: int) -> ChunkRecord | None:
        with closing(self.database.read_connection()) as connection:
            current = connection.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
            if current is None:
                return None
            row = _linked_or_adjacent_chunk(connection, current, "previous")
        return _chunk_from_row(row) if row else None


def _linked_or_adjacent_chunk(
    connection: sqlite3.Connection,
    current: sqlite3.Row,
    direction: str,
) -> sqlite3.Row | None:
    link_column = "next_chunk_id" if direction == "next" else "previous_chunk_id"
    linked_id = current[link_column]
    if linked_id is not None:
        return connection.execute("SELECT * FROM chunks WHERE id = ?", (linked_id,)).fetchone()

    offset = 1 if direction == "next" else -1
    return connection.execute(
        "SELECT * FROM chunks WHERE paper_id = ? AND chunk_index = ?",
        (current["paper_id"], int(current["chunk_index"]) + offset),
    ).fetchone()


def _chunk_from_row(row: sqlite3.Row) -> ChunkRecord:
    return ChunkRecord(
        id=int(row["id"]),
        paper_id=int(row["paper_id"]),
        chunk_index=int(row["chunk_index"]),
        chunk_type=row["chunk_type"],
        section_title=row["section_title"],
        subsection_title=row["subsection_title"],
        page_start=int(row["page_start"]),
        page_end=int(row["page_end"]),
        original_text=row["original_text"],
        previous_chunk_id=row["previous_chunk_id"],
        next_chunk_id=row["next_chunk_id"],
        word_count=int(row["word_count"]),
        char_count=int(row["char_count"]),
    )
