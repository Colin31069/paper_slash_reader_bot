from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.chunker import ChunkerService
from app.config import Settings
from app.contracts import FileImportStatus, ParseStatus, ServiceResult
from app.contracts.chunker import ChunkRequest
from app.contracts.figures import ChunkFigureCreate, FigureMatchRequest
from app.contracts.imports import ImportRequest, ImportResult
from app.contracts.parser import ParseRequest, ParseResult
from app.contracts.results import AppError
from app.figures import FigureMatchService
from app.parser import ParserPipeline, PendingParserPipeline
from app.storage import Database
from app.storage.records import ChunkRecord, FileRecord, PaperRecord
from app.storage.repositories import ChunkRepository, FileRepository, FigureRepository, PaperRepository
from app.utils.filenames import normalize_filename
from app.utils.hashing import sha256_file
from app.utils.time import utc_now_iso


class ImportService:
    def __init__(
        self,
        database: Database,
        settings: Settings,
        parser_pipeline: ParserPipeline | PendingParserPipeline | None = None,
    ) -> None:
        self.database = database
        self.settings = settings
        self.file_repository = FileRepository(database)
        self.paper_repository = PaperRepository(database)
        self.chunk_repository = ChunkRepository(database)
        self.figure_repository = FigureRepository(database)
        self.chunker = ChunkerService()
        self.figure_matcher = FigureMatchService()
        self.parser_pipeline = parser_pipeline or ParserPipeline(
            scanned_min_chars_per_page=settings.pdf.scanned_pdf_min_chars_per_page
        )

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
        except Exception as exc:  # pragma: no cover - filesystem/SQLite boundary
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

    def reparse_paper(self, paper_id: int) -> ServiceResult[ImportResult]:
        """Re-run parser and chunker for an already-imported paper."""
        paper = self.paper_repository.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(AppError("paper_not_found", f"Paper {paper_id} not found."))
        file_record = self.file_repository.get_by_id(paper.file_id)
        if file_record is None:
            return ServiceResult.failure(
                AppError("file_not_found", f"File record for paper {paper_id} not found.")
            )
        canonical_path = Path(file_record.file_path)
        if not canonical_path.exists():
            return ServiceResult.failure(
                AppError("file_missing", f"Canonical PDF not found: {canonical_path}")
            )

        now = utc_now_iso()
        try:
            self.paper_repository.mark_parse_status(paper_id, ParseStatus.PARSING.value, None, now)
            parse_result = self._run_parser(file_record, paper_id, canonical_path)
            if self._parse_result_is_unreadable(parse_result):
                parse_status, error_message = self._unreadable_parse_state(parse_result)
                self.paper_repository.mark_parse_status(
                    paper_id, parse_status, _warnings_json(parse_result), now
                )
                self.file_repository.mark_parse_status(
                    file_record.id, parse_status, error_message, now
                )
                refreshed = self.paper_repository.get_by_id(paper_id)
                return ServiceResult.success(
                    ImportResult(
                        file_id=file_record.id,
                        paper_id=paper_id,
                        file_hash=file_record.file_hash,
                        import_status=FileImportStatus.IMPORTED.value,
                        parse_status=refreshed.parse_status if refreshed else parse_status,
                        title=refreshed.title if refreshed else paper.title,
                        total_chunks=0,
                        total_figures=0,
                        duplicate_of_paper_id=None,
                    )
                )
            total_chunks, _ = self._persist_chunks(parse_result, file_record.id, paper_id, now)
            refreshed = self.paper_repository.get_by_id(paper_id)
            return ServiceResult.success(
                ImportResult(
                    file_id=file_record.id,
                    paper_id=paper_id,
                    file_hash=file_record.file_hash,
                    import_status=FileImportStatus.IMPORTED.value,
                    parse_status=refreshed.parse_status if refreshed else ParseStatus.PARSED.value,
                    title=refreshed.title if refreshed else None,
                    total_chunks=total_chunks,
                    total_figures=0,
                    duplicate_of_paper_id=None,
                )
            )
        except Exception as exc:
            self.paper_repository.mark_parse_status(
                paper_id, ParseStatus.FAILED.value, _error_json("reparse_failed", str(exc)), now
            )
            self.file_repository.mark_parse_status(file_record.id, ParseStatus.FAILED.value, str(exc), now)
            return ServiceResult.failure(AppError("reparse_failed", str(exc)))

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _import_existing_file(self, file_record: FileRecord, now_utc: str) -> ImportResult:
        paper = self.paper_repository.get_by_file_id(file_record.id)
        if paper is not None:
            self.file_repository.mark_imported(
                file_record.id, file_record.file_path, paper.id, now_utc
            )
            return _result_from_records(
                file_record=file_record,
                paper=paper,
                import_status=FileImportStatus.IMPORTED.value,
                duplicate_of_paper_id=paper.id,
            )
        return self._import_new_file(file_record, Path(file_record.file_path), now_utc)

    def _import_new_file(
        self, file_record: FileRecord, source_path: Path, now_utc: str
    ) -> ImportResult:
        self.file_repository.mark_importing(file_record.id, now_utc)
        canonical_path = self._canonical_pdf_path(file_record)
        paper_id_for_failure: int | None = None
        try:
            canonical_path.parent.mkdir(parents=True, exist_ok=True)
            if source_path.resolve() != canonical_path.resolve():
                shutil.copy2(source_path, canonical_path)

            parse_result = self._run_parser(file_record, None, canonical_path)

            initial_status = self._initial_parse_status(parse_result)
            warnings_json = _warnings_json(parse_result)
            paper = self.paper_repository.create_paper_from_parse(
                file_id=file_record.id,
                title=parse_result.title,
                short_title=parse_result.short_title,
                authors_text=parse_result.authors_text,
                total_pages=parse_result.total_pages,
                parse_status=initial_status,
                parse_warnings_json=warnings_json,
                now_utc=now_utc,
            )
            paper_id_for_failure = paper.id
            self.file_repository.mark_imported(
                file_record.id, str(canonical_path), paper.id, now_utc
            )

            total_chunks = 0
            if self._parse_result_is_readable(parse_result):
                total_chunks, _ = self._persist_chunks(
                    parse_result, file_record.id, paper.id, now_utc
                )
            else:
                _, error_message = self._unreadable_parse_state(parse_result)
                self.file_repository.mark_parse_status(
                    file_record.id, initial_status, error_message, now_utc
                )

            refreshed_paper = self.paper_repository.get_by_id(paper.id) or paper
            refreshed_file = self.file_repository.get_by_id(file_record.id) or file_record
            return _result_from_records(
                file_record=refreshed_file,
                paper=refreshed_paper,
                import_status=FileImportStatus.IMPORTED.value,
                duplicate_of_paper_id=None,
            )
        except Exception as exc:
            self.file_repository.mark_failed(file_record.id, str(exc), now_utc)
            if paper_id_for_failure is not None:
                self.paper_repository.mark_parse_status(
                    paper_id_for_failure,
                    ParseStatus.FAILED.value,
                    _error_json("parse_failed", str(exc)),
                    now_utc,
                )
            return ImportResult(
                file_id=file_record.id,
                paper_id=paper_id_for_failure,
                file_hash=file_record.file_hash,
                import_status=FileImportStatus.FAILED.value,
                parse_status=ParseStatus.FAILED.value,
                title=None,
                total_chunks=None,
                total_figures=None,
                duplicate_of_paper_id=None,
            )

    def _run_parser(
        self,
        file_record: FileRecord,
        paper_id: int | None,
        canonical_path: Path,
    ) -> ParseResult:
        return self.parser_pipeline.parse(
            ParseRequest(
                file_id=file_record.id,
                paper_id=paper_id,
                pdf_path=str(canonical_path),
                original_filename=file_record.original_filename,
                file_hash=file_record.file_hash,
                output_dir=str(self.settings.storage.extracted_dir),
                render_dpi=self.settings.pdf.render_dpi,
            )
        )

    def _persist_chunks(
        self,
        parse_result: ParseResult,
        file_id: int,
        paper_id: int,
        now_utc: str,
    ) -> tuple[int, int]:
        """Chunk paragraphs, match figures, and persist to DB."""
        chunk_plan = self.chunker.build_chunks(
            ChunkRequest(
                paper_id=paper_id,
                paragraphs=parse_result.paragraphs,
                chunking_mode=self.settings.reading.default_chunking_mode,
                paragraphs_per_chunk=self.settings.reading.default_paragraphs_per_chunk,
                target_words=self.settings.reading.default_target_words,
            )
        )
        chunk_records = self.chunk_repository.replace_chunks_for_paper(
            paper_id, chunk_plan.chunks
        )
        total_chunks = len(chunk_records)
        self.paper_repository.update_total_chunks(paper_id, total_chunks)

        total_figures = 0
        if parse_result.captions or parse_result.page_assets:
            try:
                total_figures = self._persist_figures(parse_result, paper_id, chunk_records)
            except Exception:
                # Figure matching failures must not abort chunk persistence.
                pass

        warnings_json = _warnings_json(parse_result)
        self.paper_repository.mark_parse_status(
            paper_id, ParseStatus.PARSED.value, warnings_json, now_utc
        )
        self.file_repository.mark_parse_status(file_id, ParseStatus.PARSED.value, None, now_utc)
        return total_chunks, total_figures

    def _persist_figures(
        self,
        parse_result: ParseResult,
        paper_id: int,
        chunk_records: list[ChunkRecord],
    ) -> int:
        """Run figure matching and persist figures and chunk-figure links."""
        plan = self.figure_matcher.match(
            FigureMatchRequest(
                paper_id=paper_id,
                chunks=chunk_records,
                captions=parse_result.captions,
                page_assets=parse_result.page_assets,
                output_dir=str(self.settings.storage.extracted_dir),
            )
        )
        if not plan.figures:
            return 0

        figure_records = self.figure_repository.replace_figures_for_paper(
            paper_id, plan.figures
        )

        # Build label → figure_id map for resolving links.
        label_to_id: dict[str, int] = {}
        for fig in figure_records:
            if fig.figure_label and fig.figure_label not in label_to_id:
                label_to_id[fig.figure_label] = fig.id

        resolved_links = [
            ChunkFigureCreate(
                chunk_id=link.chunk_id,
                figure_id=label_to_id[link.figure_label],
                figure_label=link.figure_label,
                relation_type=link.relation_type,
                confidence_score=link.confidence_score,
                insertion_order=link.insertion_order,
            )
            for link in plan.links
            if link.figure_label and link.figure_label in label_to_id
        ]
        if resolved_links:
            self.figure_repository.replace_chunk_figure_links(resolved_links)

        return len(figure_records)

    def _canonical_pdf_path(self, file_record: FileRecord) -> Path:
        hash_prefix = file_record.file_hash[:16]
        return (
            self.settings.storage.papers_dir
            / f"{hash_prefix}-{file_record.normalized_filename}"
        )

    def _initial_parse_status(self, parse_result: ParseResult) -> str:
        if parse_result.is_scanned_like:
            return ParseStatus.UNSUPPORTED_SCANNED.value
        if not parse_result.paragraphs:
            return ParseStatus.FAILED.value
        return ParseStatus.PARSING.value

    def _parse_result_is_readable(self, parse_result: ParseResult) -> bool:
        return not self._parse_result_is_unreadable(parse_result)

    def _parse_result_is_unreadable(self, parse_result: ParseResult) -> bool:
        return parse_result.is_scanned_like or not parse_result.paragraphs

    def _unreadable_parse_state(self, parse_result: ParseResult) -> tuple[str, str]:
        if parse_result.is_scanned_like:
            return (
                ParseStatus.UNSUPPORTED_SCANNED.value,
                "PDF appears to be scanned or has too little extractable text. OCR is not supported in the MVP.",
            )
        return (
            ParseStatus.FAILED.value,
            "No readable text paragraphs were extracted from the PDF.",
        )


def _warnings_json(parse_result: ParseResult) -> str:
    return json.dumps(
        [w.__dict__ for w in parse_result.warnings],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _error_json(code: str, message: str) -> str:
    return json.dumps(
        [{"code": code, "message": message, "page_number": None, "details": None}],
        ensure_ascii=False,
        separators=(",", ":"),
    )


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
