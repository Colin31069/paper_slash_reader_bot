from __future__ import annotations

from app.config.settings import (
    AppSettings,
    PdfSettings,
    ReadingSettings,
    Settings,
    StorageSettings,
    TelegramSettings,
)
from app.contracts import FileImportStatus, ParseStatus, SourceType
from app.contracts.imports import ImportRequest
from app.importer import ImportService
from app.parser import PendingParserPipeline
from app.scanner import InboxScanner
from app.storage import Database
from app.storage.repositories import FileRepository, PaperRepository


def test_import_service_imports_tracked_local_pdf(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    inbox_dir = tmp_path / "inbox"
    inbox_dir.mkdir()
    pdf_path = inbox_dir / "A Local Paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\nlocal paper\n")

    file_repository = FileRepository(database)
    scan_result = InboxScanner(inbox_dir, file_repository).scan(now_utc="2026-05-01T00:00:00Z")
    settings = _settings(tmp_path)

    result = ImportService(database, settings, PendingParserPipeline()).import_tracked_file(
        scan_result.new_files[0].id
    )

    assert result.ok is True
    assert result.value is not None
    assert result.value.import_status == FileImportStatus.IMPORTED.value
    assert result.value.parse_status in (
        ParseStatus.PARSED.value,
        ParseStatus.PARSING.value,
        ParseStatus.PENDING.value,
    )
    assert result.value.paper_id is not None
    assert (settings.storage.papers_dir / f"{result.value.file_hash[:16]}-A Local Paper.pdf").exists()

    file_record = file_repository.get_by_id(result.value.file_id)
    paper = PaperRepository(database).get_by_id(result.value.paper_id)
    assert file_record is not None
    assert file_record.linked_paper_id == result.value.paper_id
    assert paper is not None
    assert paper.title == "A Local Paper"


def test_import_service_does_not_duplicate_papers_by_hash(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    first_pdf = tmp_path / "first.pdf"
    second_pdf = tmp_path / "second.pdf"
    content = b"%PDF-1.4\nsame paper\n"
    first_pdf.write_bytes(content)
    second_pdf.write_bytes(content)
    settings = _settings(tmp_path)
    service = ImportService(database, settings, PendingParserPipeline())

    first = service.import_pdf(
        ImportRequest(
            source_type=SourceType.TELEGRAM_UPLOAD.value,
            source_path=str(first_pdf),
            original_filename="first.pdf",
            telegram_file_id="tg-file-1",
            telegram_file_unique_id="unique-1",
            user_id=1,
        )
    )
    second = service.import_pdf(
        ImportRequest(
            source_type=SourceType.TELEGRAM_UPLOAD.value,
            source_path=str(second_pdf),
            original_filename="second.pdf",
            telegram_file_id="tg-file-2",
            telegram_file_unique_id="unique-2",
            user_id=1,
        )
    )

    assert first.ok is True
    assert second.ok is True
    assert first.value is not None
    assert second.value is not None
    assert second.value.paper_id == first.value.paper_id
    assert second.value.duplicate_of_paper_id == first.value.paper_id
    assert FileRepository(database).count_all() == 1


def _settings(tmp_path) -> Settings:
    return Settings(
        app=AppSettings(name="test", environment="test", log_level="INFO", timezone="UTC"),
        storage=StorageSettings(
            database_path=tmp_path / "db" / "app.sqlite3",
            inbox_dir=tmp_path / "inbox",
            papers_dir=tmp_path / "papers",
            extracted_dir=tmp_path / "extracted",
            logs_dir=tmp_path / "logs",
            manifests_dir=tmp_path / "manifests",
        ),
        reading=ReadingSettings(
            default_chunking_mode="target_words",
            default_target_words=300,
            default_paragraphs_per_chunk=2,
        ),
        telegram=TelegramSettings(
            bot_token=None,
            allowed_user_ids=(),
            default_image_delivery="document",
            allow_unlisted_users=True,
        ),
        pdf=PdfSettings(render_dpi=220, scanned_pdf_min_chars_per_page=50),
    )
