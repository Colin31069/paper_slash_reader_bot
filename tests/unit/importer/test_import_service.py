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
from app.contracts.parser import ParsedParagraph, ParseRequest, ParseResult
from app.importer import ImportService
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

    result = ImportService(database, settings, _ReadableParser()).import_tracked_file(
        scan_result.new_files[0].id
    )

    assert result.ok is True
    assert result.value is not None
    assert result.value.import_status == FileImportStatus.IMPORTED.value
    assert result.value.parse_status == ParseStatus.PARSED.value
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
    service = ImportService(database, settings, _ReadableParser())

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


def test_import_service_marks_scanned_pdf_as_unsupported(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    pdf_path = tmp_path / "scan.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")
    settings = _settings(tmp_path)

    result = ImportService(database, settings, _ScannedParser()).import_pdf(
        ImportRequest(
            source_type=SourceType.LOCAL_INBOX.value,
            source_path=str(pdf_path),
            original_filename="scan.pdf",
            telegram_file_id=None,
            telegram_file_unique_id=None,
            user_id=None,
        )
    )

    assert result.ok is True
    assert result.value is not None
    assert result.value.parse_status == ParseStatus.UNSUPPORTED_SCANNED.value
    file_record = FileRepository(database).get_by_id(result.value.file_id)
    paper = PaperRepository(database).get_by_id(result.value.paper_id)
    assert file_record is not None
    assert file_record.parse_status == ParseStatus.UNSUPPORTED_SCANNED.value
    assert "OCR is not supported" in (file_record.error_message or "")
    assert paper is not None
    assert paper.total_chunks == 0


def test_import_service_marks_empty_text_pdf_as_failed(tmp_path):
    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")
    settings = _settings(tmp_path)

    result = ImportService(database, settings, _EmptyTextParser()).import_pdf(
        ImportRequest(
            source_type=SourceType.LOCAL_INBOX.value,
            source_path=str(pdf_path),
            original_filename="empty.pdf",
            telegram_file_id=None,
            telegram_file_unique_id=None,
            user_id=None,
        )
    )

    assert result.ok is True
    assert result.value is not None
    assert result.value.parse_status == ParseStatus.FAILED.value
    file_record = FileRepository(database).get_by_id(result.value.file_id)
    assert file_record is not None
    assert file_record.parse_status == ParseStatus.FAILED.value
    assert "No readable text" in (file_record.error_message or "")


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


class _ReadableParser:
    def parse(self, request: ParseRequest) -> ParseResult:
        return ParseResult(
            title="A Local Paper",
            short_title="A Local Paper",
            authors_text=None,
            total_pages=1,
            paragraphs=[
                ParsedParagraph(
                    paragraph_index=1,
                    text="This is original extracted paper text.",
                    page_start=1,
                    page_end=1,
                    section_title="Introduction",
                    subsection_title=None,
                    bbox_json=None,
                    reading_order=1,
                )
            ],
            captions=[],
            page_assets=[],
            warnings=[],
            is_scanned_like=False,
        )


class _ScannedParser:
    def parse(self, request: ParseRequest) -> ParseResult:
        return ParseResult(
            title="Scanned Paper",
            short_title="Scanned Paper",
            authors_text=None,
            total_pages=2,
            paragraphs=[],
            captions=[],
            page_assets=[],
            warnings=[],
            is_scanned_like=True,
        )


class _EmptyTextParser:
    def parse(self, request: ParseRequest) -> ParseResult:
        return ParseResult(
            title="Empty Paper",
            short_title="Empty Paper",
            authors_text=None,
            total_pages=1,
            paragraphs=[],
            captions=[],
            page_assets=[],
            warnings=[],
            is_scanned_like=False,
        )
