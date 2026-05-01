from __future__ import annotations

import sqlite3
from contextlib import closing

from app.contracts.figures import ChunkFigureCreate, FigureCreate
from app.storage.db import Database
from app.storage.records import FigureRecord


class FigureRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def replace_figures_for_paper(
        self,
        paper_id: int,
        figures: list[FigureCreate],
    ) -> list[FigureRecord]:
        with self.database.transaction() as connection:
            connection.execute(
                """
                DELETE FROM chunk_figures
                WHERE chunk_id IN (SELECT id FROM chunks WHERE paper_id = ?)
                """,
                (paper_id,),
            )
            connection.execute("DELETE FROM figures WHERE paper_id = ?", (paper_id,))

            for figure in figures:
                connection.execute(
                    """
                    INSERT INTO figures (
                        paper_id, asset_type, figure_label, page_number, image_path,
                        caption_text, inserted_after_chunk_id, extraction_method, confidence_score
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        figure.asset_type,
                        figure.figure_label,
                        figure.page_number,
                        figure.image_path,
                        figure.caption_text,
                        figure.inserted_after_chunk_id,
                        figure.extraction_method,
                        figure.confidence_score,
                    ),
                )

            rows = connection.execute(
                "SELECT * FROM figures WHERE paper_id = ? ORDER BY page_number, id",
                (paper_id,),
            ).fetchall()
        return [_figure_from_row(row) for row in rows]

    def replace_chunk_figure_links(
        self,
        links: list[ChunkFigureCreate],
    ) -> None:
        if not links:
            return

        chunk_ids = sorted({link.chunk_id for link in links})
        placeholders = ",".join("?" for _ in chunk_ids)
        with self.database.transaction() as connection:
            connection.execute(
                f"DELETE FROM chunk_figures WHERE chunk_id IN ({placeholders})",
                chunk_ids,
            )
            for link in links:
                connection.execute(
                    """
                    INSERT INTO chunk_figures (
                        chunk_id, figure_id, figure_label, relation_type,
                        confidence_score, insertion_order
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        link.chunk_id,
                        link.figure_id,
                        link.figure_label,
                        link.relation_type,
                        link.confidence_score,
                        link.insertion_order,
                    ),
                )

    def list_for_chunk(self, chunk_id: int) -> list[FigureRecord]:
        with closing(self.database.read_connection()) as connection:
            rows = connection.execute(
                """
                SELECT f.*
                FROM chunk_figures cf
                JOIN figures f ON f.id = cf.figure_id
                WHERE cf.chunk_id = ?
                ORDER BY cf.insertion_order, f.id
                """,
                (chunk_id,),
            ).fetchall()
        return [_figure_from_row(row) for row in rows]

    def list_for_paper(self, paper_id: int) -> list[FigureRecord]:
        with closing(self.database.read_connection()) as connection:
            rows = connection.execute(
                "SELECT * FROM figures WHERE paper_id = ? ORDER BY page_number, id",
                (paper_id,),
            ).fetchall()
        return [_figure_from_row(row) for row in rows]


def _figure_from_row(row: sqlite3.Row) -> FigureRecord:
    return FigureRecord(
        id=int(row["id"]),
        paper_id=int(row["paper_id"]),
        asset_type=row["asset_type"],
        figure_label=row["figure_label"],
        page_number=int(row["page_number"]),
        image_path=row["image_path"],
        caption_text=row["caption_text"],
        inserted_after_chunk_id=row["inserted_after_chunk_id"],
        extraction_method=row["extraction_method"],
        confidence_score=float(row["confidence_score"]),
    )
