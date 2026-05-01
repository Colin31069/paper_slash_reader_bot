"""Reading service: start/resume sessions, advance progress, show progress view."""
from __future__ import annotations

from app.contracts import ParseStatus, ReadingStatus, ServiceResult
from app.contracts.reading import AdvanceView, ChunkView, ProgressSettingsSnapshot, ProgressView
from app.contracts.results import AppError
from app.storage import Database
from app.storage.records import ChunkRecord, FigureRecord, PaperRecord
from app.storage.repositories import (
    ChunkRepository,
    FigureRepository,
    PaperRepository,
    ProgressRepository,
    SettingsRepository,
)


class ReadingService:
    def __init__(self, database: Database) -> None:
        self.database = database
        self.chunk_repo = ChunkRepository(database)
        self.figure_repo = FigureRepository(database)
        self.paper_repo = PaperRepository(database)
        self.progress_repo = ProgressRepository(database)
        self.settings_repo = SettingsRepository(database)

    def start_or_resume(
        self,
        user_id: int,
        paper_id: int,
        now_utc: str,
    ) -> ServiceResult[ChunkView]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        if paper.parse_status != ParseStatus.PARSED.value:
            return ServiceResult.failure(
                AppError(
                    "paper_not_parsed",
                    f"Paper is not ready for reading (status: {paper.parse_status}).",
                )
            )
        if paper.total_chunks == 0:
            return ServiceResult.failure(
                AppError("no_chunks", "This paper has no readable chunks.")
            )

        settings = self.settings_repo.get_or_create(user_id)
        snapshot = ProgressSettingsSnapshot(
            chunking_mode=settings.chunking_mode,
            paragraphs_per_chunk=settings.paragraphs_per_chunk,
            target_words=settings.target_words,
        )

        progress = self.progress_repo.get_progress(user_id, paper_id)
        first_chunk_id: int
        if progress is None:
            first_chunk = self.chunk_repo.get_first_chunk(paper_id)
            if first_chunk is None:
                return ServiceResult.failure(AppError("no_chunks", "No chunks found."))
            first_chunk_id = first_chunk.id
        else:
            first_chunk_id = progress.current_chunk_id

        progress = self.progress_repo.ensure_progress(
            user_id=user_id,
            paper_id=paper_id,
            first_chunk_id=first_chunk_id,
            settings_snapshot=snapshot,
            now_utc=now_utc,
        )
        chunk = self.chunk_repo.get_by_id(progress.current_chunk_id)
        if chunk is None:
            return ServiceResult.failure(AppError("chunk_not_found", "Current chunk not found."))

        return ServiceResult.success(
            _build_chunk_view(chunk, paper, progress.progress_version, self.figure_repo)
        )

    def mark_read_and_next(
        self,
        user_id: int,
        paper_id: int,
        chunk_id: int,
        version: int,
        now_utc: str,
    ) -> ServiceResult[AdvanceView]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        try:
            result = self.progress_repo.mark_read_and_advance(
                user_id=user_id,
                paper_id=paper_id,
                callback_chunk_id=chunk_id,
                callback_version=version,
                now_utc=now_utc,
            )
        except ValueError as exc:
            return ServiceResult.failure(AppError("progress_error", str(exc)))

        if result.completed:
            return ServiceResult.success(
                AdvanceView(
                    status=result.status,
                    current_chunk=None,
                    completed=True,
                    duplicate_or_stale_callback=False,
                )
            )

        if result.duplicate_or_stale_callback:
            chunk = (
                self.chunk_repo.get_by_id(result.current_chunk_id)
                if result.current_chunk_id
                else None
            )
            return ServiceResult.success(
                AdvanceView(
                    status=result.status,
                    current_chunk=(
                        _build_chunk_view(chunk, paper, result.progress_version, self.figure_repo)
                        if chunk
                        else None
                    ),
                    completed=False,
                    duplicate_or_stale_callback=True,
                )
            )

        next_chunk = (
            self.chunk_repo.get_by_id(result.current_chunk_id)
            if result.current_chunk_id
            else None
        )
        if next_chunk is None:
            return ServiceResult.failure(AppError("chunk_not_found", "Next chunk not found."))

        return ServiceResult.success(
            AdvanceView(
                status=result.status,
                current_chunk=_build_chunk_view(
                    next_chunk, paper, result.progress_version, self.figure_repo
                ),
                completed=False,
                duplicate_or_stale_callback=False,
            )
        )

    def previous_chunk(
        self,
        user_id: int,
        paper_id: int,
        chunk_id: int,
    ) -> ServiceResult[ChunkView]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        prev_chunk = self.chunk_repo.get_previous_chunk(chunk_id)
        if prev_chunk is None:
            return ServiceResult.failure(
                AppError("no_previous_chunk", "This is the first chunk.")
            )
        progress = self.progress_repo.get_progress(user_id, paper_id)
        version = progress.progress_version if progress else 0
        return ServiceResult.success(
            _build_chunk_view(prev_chunk, paper, version, self.figure_repo)
        )

    def get_progress_view(
        self,
        user_id: int,
        paper_id: int,
    ) -> ServiceResult[ProgressView]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        progress = self.progress_repo.get_progress(user_id, paper_id)
        reading_status = progress.reading_status if progress else ReadingStatus.UNREAD.value

        current_chunk_index: int | None = None
        current_section: str | None = None
        if progress and progress.current_chunk_id:
            chunk = self.chunk_repo.get_by_id(progress.current_chunk_id)
            if chunk:
                current_chunk_index = chunk.chunk_index
                current_section = chunk.section_title

        total = paper.total_chunks
        if reading_status == ReadingStatus.COMPLETED.value:
            percent = 100
        elif current_chunk_index and total > 0:
            percent = int((current_chunk_index - 1) / total * 100)
        else:
            percent = 0

        return ServiceResult.success(
            ProgressView(
                paper_id=paper_id,
                paper_short_title=paper.short_title,
                reading_status=reading_status,
                current_chunk_index=current_chunk_index,
                total_chunks=total,
                percent_complete=percent,
                current_section=current_section,
                last_updated_at=progress.updated_at if progress else None,
            )
        )

    def resume_active_session(self, user_id: int, now_utc: str) -> ServiceResult[ChunkView]:
        """Resume the most recently active reading session across all papers."""
        progress = self.progress_repo.get_active_session(user_id)
        if progress is None:
            return ServiceResult.failure(
                AppError("no_active_session", "No active reading session found.")
            )
        return self.start_or_resume(user_id, progress.paper_id, now_utc)

    def stop_session(self, user_id: int, paper_id: int, now_utc: str) -> ServiceResult[None]:
        """Stop the active reading session for a paper without deleting progress."""
        self.progress_repo.stop_active_session(user_id, paper_id, now_utc)
        return ServiceResult.success(None)

    def delete_reading_record(self, user_id: int, paper_id: int) -> ServiceResult[None]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        self.progress_repo.delete_progress(user_id, paper_id)
        return ServiceResult.success(None)

    def restart_paper(
        self, user_id: int, paper_id: int, now_utc: str
    ) -> ServiceResult[ChunkView]:
        paper = self.paper_repo.get_by_id(paper_id)
        if paper is None:
            return ServiceResult.failure(
                AppError("paper_not_found", f"Paper {paper_id} not found.")
            )
        if paper.parse_status != ParseStatus.PARSED.value:
            return ServiceResult.failure(
                AppError("paper_not_parsed", "Paper is not parsed yet.")
            )
        first_chunk = self.chunk_repo.get_first_chunk(paper_id)
        if first_chunk is None:
            return ServiceResult.failure(AppError("no_chunks", "No chunks found."))

        progress = self.progress_repo.reset_progress(
            user_id=user_id,
            paper_id=paper_id,
            first_chunk_id=first_chunk.id,
            now_utc=now_utc,
        )
        return ServiceResult.success(
            _build_chunk_view(first_chunk, paper, progress.progress_version, self.figure_repo)
        )


def _build_chunk_view(
    chunk: ChunkRecord,
    paper: PaperRecord,
    progress_version: int,
    figure_repo: FigureRepository,
) -> ChunkView:
    figures: list[FigureRecord] = figure_repo.list_for_chunk(chunk.id)
    return ChunkView(
        paper_id=paper.id,
        paper_short_title=paper.short_title,
        chunk_id=chunk.id,
        chunk_index=chunk.chunk_index,
        total_chunks=paper.total_chunks,
        section_title=chunk.section_title,
        subsection_title=chunk.subsection_title,
        page_start=chunk.page_start,
        page_end=chunk.page_end,
        original_text=chunk.original_text,
        progress_version=progress_version,
        related_figures=figures,
    )
