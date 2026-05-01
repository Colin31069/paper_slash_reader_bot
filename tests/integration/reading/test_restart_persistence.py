from __future__ import annotations

from app.contracts import ChunkingMode, ChunkType, ParseStatus, SourceType
from app.contracts.chunker import ChunkCreate
from app.contracts.reading import ProgressSettingsSnapshot
from app.storage import Database
from app.storage.repositories import (
    ChunkRepository,
    FileRepository,
    PaperRepository,
    ProgressRepository,
    UserRepository,
)


NOW = "2026-05-01T00:00:00Z"


def test_reading_progress_survives_database_reopen(tmp_path):
    database_path = tmp_path / "db" / "app.sqlite3"
    first_database = Database(database_path)
    first_database.initialize()
    user_id, paper_id, first_chunk_id = _seed_reading_progress(first_database)

    reopened_database = Database(database_path)
    reopened_database.initialize()
    progress = ProgressRepository(reopened_database).get_progress(user_id, paper_id)

    assert progress is not None
    assert progress.current_chunk_id == first_chunk_id
    assert progress.reading_status == "reading"


def _seed_reading_progress(database: Database) -> tuple[int, int, int]:
    user = UserRepository(database).upsert_from_telegram(
        telegram_user_id=123,
        username=None,
        first_name=None,
        is_allowed=True,
        now_utc=NOW,
    )
    file_record = FileRepository(database).create_seen_file(
        source_type=SourceType.LOCAL_INBOX.value,
        original_filename="Paper.pdf",
        normalized_filename="Paper.pdf",
        file_path="/app/data/papers/Paper.pdf",
        file_hash="c" * 64,
        file_size=128,
        last_seen_at=NOW,
    )
    paper = PaperRepository(database).create_paper_from_parse(
        file_id=file_record.id,
        title="Persistent Paper",
        short_title="Persistent Paper",
        authors_text=None,
        total_pages=1,
        parse_status=ParseStatus.PARSED.value,
        parse_warnings_json="[]",
        now_utc=NOW,
    )
    chunk = ChunkRepository(database).replace_chunks_for_paper(
        paper.id,
        [
            ChunkCreate(
                paper_id=paper.id,
                chunk_index=1,
                chunk_type=ChunkType.TEXT.value,
                section_title=None,
                subsection_title=None,
                page_start=1,
                page_end=1,
                original_text="Original paper text.",
                previous_chunk_index=None,
                next_chunk_index=None,
                word_count=3,
                char_count=20,
            )
        ],
    )[0]
    PaperRepository(database).update_total_chunks(paper.id, 1)
    ProgressRepository(database).ensure_progress(
        user_id=user.id,
        paper_id=paper.id,
        first_chunk_id=chunk.id,
        settings_snapshot=ProgressSettingsSnapshot(
            chunking_mode=ChunkingMode.PARAGRAPH_COUNT.value,
            paragraphs_per_chunk=1,
            target_words=None,
        ),
        now_utc=NOW,
    )
    return user.id, paper.id, chunk.id
