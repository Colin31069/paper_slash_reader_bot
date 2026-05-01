from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.config import Settings
from app.contracts import FileImportStatus, ParseStatus, ServiceResult
from app.contracts.imports import ImportRequest, ImportResult
from app.contracts.parser import ParseRequest
from app.contracts.results import AppError
from app.parser import PendingParserPipeline
from app.storage import Database
from app.storage.records import FileRecord, PaperRecord
from app.storage.repositories import FileRepository, PaperRepository
from app.utils.filenames import normalize_filename
from app.utils.hashing import sha256_file
from app.utils.time import utc_now_iso


class ImportService:
    def __init__(
        self,
        database: Database,
        settings: Settings,
        parser_pipeline: PendingParserPipeline | None = None,
    ) -> None:
        self.database = database
        self.settings = settings
        self.file_repository = FileRepository(database)
        self.paper_repository = PaperRepository(database)
        self.parser_pipeline = parser_pipeline or PendingParserPipeline()

    def import_pdf(self, import_request: ImportRequest) -> ServiceResult[ImportResult]:
        source_path = Path(import_request.source_path)
        if not source_path.exists() or not source_path.is_file():
            return ServiceResult.failure(
                AppError("import_source_missing", f"PDF source does not exist: {source_path}")
            )
        if source_path.suffix.lower() != ".pdf":
            return ServiceResult.failure(
                AppError("not_pdf", "Only PDF files can be imported.")
            )

        now = utc_now_iso()
        try:
            file_hash = sha256_file(source_path)
            file_size = source_path.stat().st_size
            normalized_filename = normalize_filename(import_request.original_filename)

            existing_file = self.file_repository.get_by_hash(file_hash)
            if existing_file is not None:
                return ServiceResult.success(self._import_existing_file(existing_file, now))

            file_record = self.file_repository.create_seen_file(
                source_type=import_request.source_type,
                original_filename=import_request.original_filename,
                normalized_filename=normalized_filename,
                file_path=str(source_path),
                file_hash=file_hash,
                file_size=file_size,
                last_seen_at=now,
                telegram_file_id=import_request.telegram_file_id,
                telegram_file_unique_id=import_request.telegram_file_unique_id,
            )
            return ServiceResult.success(self._import_new_file(file_record, source_path, now))
        except Exception as exc:  # pragma: no cover - defensive boundary for filesystem/SQLite failures
            return ServiceResult.failure(AppError("import_failed", str(exc)))

    def import_tracked_file(self, file_id: int) -> ServiceResult[ImportResult]:
        file_record = self.file_repository.get_by_id(file_id)
        if file_record is None:
            return ServiceResult.failure(AppError("file_not_found", f"File not found: {file_id}"))
        return self.import_pdf(
            ImportRequest(
                source_type=file_record.source_type,
                source_path=file_record.file_path,
                original_filename=file_record.original_filename,
                telegram_file_id=file_record.telegram_file_id,
                telegram_file_unique_id=file_record.telegram_file_unique_id,
                user_id=None,
            )
        )

    def _import_existing_file(self, file_record: FileRecord, now_utc: str) -> ImportResult:
        paper = self.paper_repository.get_by_file_id(file_record.id)
        if paper is not None:
            self.file_repository.mark_imported(file_record.id, file_record.file_path, paper.id, now_utc)
            return _result_from_records(
                file_record=file_record,
                paper=paper,
                import_status=FileImportStatus.IMPORTED.value,
                duplicate_of_paper_id=paper.id,
            )

        return self._import_new_file(file_record, Path(file_record.file_path), now_utc)

    def _import_new_file(self, file_record: FileRecord, source_path: Path, now_utc: str) -> ImportResult:
        self.file_repository.mark_importing(file_record.id, now_utc)
        canonical_path = self._canonical_pdf_path(file_record)
        try:
            canonical_path.parent.mkdir(parents=True, exist_ok=True)
            if source_path.resolve() != canonical_path.resolve():
                shutil.copy2(source_path, canonical_path)

            parse_result = self.parser_pipeline.parse(
                ParseRequest(
                    file_id=file_record.id,
                    paper_id=None,
                    pdf_path=str(canonical_path),
                    original_filename=file_record.original_filename,
                    file_hash=file_record.file_hash,
                    output_dir=str(self.settings.storage.extracted_dir),
                    render_dpi=self.settings.pdf.render_dpi,
                )
            )
            parse_status = (
                ParseStatus.UNSUPPORTED_SCANNED.value
                if parse_result.is_scanned_like
                else ParseStatus.PENDING.value
            )
            paper = self.paper_repository.create_paper_from_parse(
                file_id=file_record.id,
                title=parse_result.title,
                short_title=parse_result.short_title,
                authors_text=parse_result.authors_text,
                total_pages=parse_result.total_pages,
                parse_status=parse_status,
                parse_warnings_json=json.dumps(
                    [warning.__dict__ for warning in parse_result.warnings],
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                now_utc=now_utc,
            )
            self.file_repository.mark_imported(file_record.id, str(canonical_path), paper.id, now_utc)
            self.file_repository.mark_parse_status(file_record.id, parse_status, None, now_utc)
            return _result_from_records(
                file_record=self.file_repository.get_by_id(file_record.id) or file_record,
                paper=paper,
                import_status=FileImportStatus.IMPORTED.value,
                duplicate_of_paper_id=None,
            )
        except Exception as exc:
            self.file_repository.mark_failed(file_record.id, str(exc), now_utc)
            return ImportResult(
                file_id=file_record.id,
                paper_id=None,
                file_hash=file_record.file_hash,
                import_status=FileImportStatus.FAILED.value,
                parse_status=ParseStatus.FAILED.value,
                title=None,
                total_chunks=None,
                total_figures=None,
                duplicate_of_paper_id=None,
            )

    def _canonical_pdf_path(self, file_record: FileRecord) -> Path:
        hash_prefix = file_record.file_hash[:16]
        return self.settings.storage.papers_dir / f"{hash_prefix}-{file_record.normalized_filename}"


def _result_from_records(
    *,
    file_record: FileRecord,
    paper: PaperRecord,
    import_status: str,
    duplicate_of_paper_id: int | None,
) -> ImportResult:
    return ImportResult(
        file_id=file_record.id,
        paper_id=paper.id,
        file_hash=file_record.file_hash,
        import_status=import_status,
        parse_status=paper.parse_status,
        title=paper.title,
        total_chunks=paper.total_chunks,
        total_figures=0,
        duplicate_of_paper_id=duplicate_of_paper_id,
    )
