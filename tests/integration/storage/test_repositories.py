from __future__ import annotations

from contextlib import closing

from app.contracts import (
    AssetType,
    ChunkingMode,
    ChunkType,
    ExtractionMethod,
    FigureRelationType,
    FileImportStatus,
    ImageDelivery,
    ParseStatus,
    ReadingStatus,
    SourceType,
)
from app.contracts.chunker import ChunkCreate
from app.contracts.figures import ChunkFigureCreate, FigureCreate
from app.contracts.reading import ProgressSettingsSnapshot
from app.storage import Database
from app.storage.repositories import (
    BookmarkRepository,
    ChunkRepository,
    FigureRepository,
    FileRepository,
    PaperRepository,
    ProgressRepository,
    SettingsRepository,
    UserRepository,
)

NOW = "2026-05-01T00:00:00Z"


def test_database_initializes_schema_and_pragmas(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")

    database.initialize()

    with closing(database.read_connection()) as connection:
        migration = connection.execute(
            "SELECT version FROM schema_migrations WHERE version = '0001_initial_schema'"
        ).fetchone()
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        users_table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'users'"
        ).fetchone()

    assert migration is not None
    assert foreign_keys == 1
    assert users_table is not None


def test_repositories_create_core_records_and_settings(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()

    user = UserRepository(database).upsert_from_telegram(
        telegram_user_id=123,
        username="reader",
        first_name="Ada",
        is_allowed=True,
        now_utc=NOW,
    )
    file_record = FileRepository(database).create_seen_file(
        source_type=SourceType.LOCAL_INBOX.value,
        original_filename="Paper.pdf",
        normalized_filename="Paper.pdf",
        file_path="/app/data/inbox/Paper.pdf",
        file_hash="a" * 64,
        file_size=128,
        last_seen_at=NOW,
    )
    paper = PaperRepository(database).create_paper_from_parse(
        file_id=file_record.id,
        title="A Careful Paper",
        short_title="Careful Paper",
        authors_text="A. Reader",
        total_pages=2,
        parse_status=ParseStatus.PARSED.value,
        parse_warnings_json="[]",
        now_utc=NOW,
    )

    settings = SettingsRepository(database).get_or_create(user.id)

    assert user.is_allowed is True
    assert file_record.import_status == FileImportStatus.SEEN.value
    assert paper.short_title == "Careful Paper"
    assert settings.chunking_mode == ChunkingMode.PARAGRAPH_COUNT.value
    assert settings.paragraphs_per_chunk == 3
    assert settings.image_delivery == ImageDelivery.DOCUMENT.value


def test_chunk_and_figure_repositories_replace_and_list_records(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    paper_id = _create_paper(database)
    chunk_repository = ChunkRepository(database)

    chunks = chunk_repository.replace_chunks_for_paper(
        paper_id,
        [
            _chunk_create(paper_id, 1, "First paragraph.", None, 2),
            _chunk_create(paper_id, 2, "Second paragraph.", 1, None),
        ],
    )

    assert [chunk.chunk_index for chunk in chunks] == [1, 2]
    assert chunks[0].next_chunk_id == chunks[1].id
    assert chunk_repository.get_next_chunk(chunks[0].id).id == chunks[1].id
    assert chunk_repository.get_previous_chunk(chunks[1].id).id == chunks[0].id

    figure_repository = FigureRepository(database)
    figures = figure_repository.replace_figures_for_paper(
        paper_id,
        [
            FigureCreate(
                paper_id=paper_id,
                asset_type=AssetType.FIGURE.value,
                figure_label="Fig. 1",
                page_number=1,
                image_path="/app/data/extracted/fig1.png",
                caption_text="Fig. 1. Original caption.",
                inserted_after_chunk_id=chunks[0].id,
                extraction_method=ExtractionMethod.PAGE_RENDER.value,
                confidence_score=0.8,
            )
        ],
    )
    figure_repository.replace_chunk_figure_links(
        [
            ChunkFigureCreate(
                chunk_id=chunks[0].id,
                figure_id=figures[0].id,
                figure_label="Fig. 1",
                relation_type=FigureRelationType.REFERENCED.value,
                confidence_score=0.9,
                insertion_order=1,
            )
        ]
    )

    assert figure_repository.list_for_paper(paper_id)[0].figure_label == "Fig. 1"
    assert figure_repository.list_for_chunk(chunks[0].id)[0].caption_text == "Fig. 1. Original caption."


def test_progress_advance_is_transactional_and_idempotent(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    paper_id = _create_paper(database)
    user = UserRepository(database).upsert_from_telegram(123, None, None, True, NOW)
    chunks = ChunkRepository(database).replace_chunks_for_paper(
        paper_id,
        [
            _chunk_create(paper_id, 1, "First paragraph.", None, 2),
            _chunk_create(paper_id, 2, "Second paragraph.", 1, None),
        ],
    )
    repository = ProgressRepository(database)
    progress = repository.ensure_progress(
        user_id=user.id,
        paper_id=paper_id,
        first_chunk_id=chunks[0].id,
        settings_snapshot=ProgressSettingsSnapshot(
            chunking_mode=ChunkingMode.PARAGRAPH_COUNT.value,
            paragraphs_per_chunk=3,
            target_words=None,
        ),
        now_utc=NOW,
    )

    advanced = repository.mark_read_and_advance(user.id, paper_id, chunks[0].id, progress.progress_version, NOW)
    repeated = repository.mark_read_and_advance(user.id, paper_id, chunks[0].id, progress.progress_version, NOW)
    completed = repository.mark_read_and_advance(user.id, paper_id, chunks[1].id, advanced.progress_version, NOW)

    assert advanced.current_chunk_id == chunks[1].id
    assert advanced.duplicate_or_stale_callback is False
    assert repeated.current_chunk_id == chunks[1].id
    assert repeated.duplicate_or_stale_callback is True
    assert completed.completed is True
    assert repository.get_progress(user.id, paper_id).reading_status == ReadingStatus.COMPLETED.value


def test_bookmarks_and_settings_update(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    paper_id = _create_paper(database)
    user = UserRepository(database).upsert_from_telegram(123, None, None, True, NOW)
    chunk = ChunkRepository(database).replace_chunks_for_paper(
        paper_id,
        [_chunk_create(paper_id, 1, "Only paragraph.", None, None)],
    )[0]

    bookmark_repository = BookmarkRepository(database)
    first_toggle = bookmark_repository.toggle_bookmark(user.id, paper_id, chunk.id, NOW)
    second_toggle = bookmark_repository.toggle_bookmark(user.id, paper_id, chunk.id, NOW)
    settings = SettingsRepository(database).update_chunking(
        user.id,
        ChunkingMode.TARGET_WORDS.value,
        paragraphs_per_chunk=None,
        target_words=180,
    )
    settings = SettingsRepository(database).update_image_delivery(user.id, ImageDelivery.PHOTO.value)

    assert first_toggle.bookmarked is True
    assert first_toggle.bookmark is not None
    assert second_toggle.bookmarked is False
    assert bookmark_repository.list_for_paper(user.id, paper_id) == []
    assert settings.chunking_mode == ChunkingMode.TARGET_WORDS.value
    assert settings.target_words == 180
    assert settings.image_delivery == ImageDelivery.PHOTO.value


def _create_paper(database: Database) -> int:
    database.initialize()
    file_record = FileRepository(database).create_seen_file(
        source_type=SourceType.LOCAL_INBOX.value,
        original_filename="Paper.pdf",
        normalized_filename="Paper.pdf",
        file_path="/app/data/inbox/Paper.pdf",
        file_hash="b" * 64,
        file_size=128,
        last_seen_at=NOW,
    )
    return PaperRepository(database).create_paper_from_parse(
        file_id=file_record.id,
        title="A Careful Paper",
        short_title="Careful Paper",
        authors_text=None,
        total_pages=2,
        parse_status=ParseStatus.PARSED.value,
        parse_warnings_json=None,
        now_utc=NOW,
    ).id


def _chunk_create(
    paper_id: int,
    chunk_index: int,
    original_text: str,
    previous_chunk_index: int | None,
    next_chunk_index: int | None,
) -> ChunkCreate:
    return ChunkCreate(
        paper_id=paper_id,
        chunk_index=chunk_index,
        chunk_type=ChunkType.TEXT.value,
        section_title="Introduction",
        subsection_title=None,
        page_start=1,
        page_end=1,
        original_text=original_text,
        previous_chunk_index=previous_chunk_index,
        next_chunk_index=next_chunk_index,
        word_count=len(original_text.split()),
        char_count=len(original_text),
    )
