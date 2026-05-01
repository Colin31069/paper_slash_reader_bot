from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.contracts import SourceType
from app.storage.records import FileRecord
from app.storage.repositories import FileRepository
from app.utils.filenames import normalize_filename
from app.utils.hashing import sha256_file
from app.utils.time import utc_now_iso


@dataclass(frozen=True)
class ScanFailure:
    path: str
    error_message: str


@dataclass(frozen=True)
class InboxScanResult:
    new_files: list[FileRecord] = field(default_factory=list)
    duplicate_files: list[FileRecord] = field(default_factory=list)
    failed_files: list[ScanFailure] = field(default_factory=list)

    @property
    def new_count(self) -> int:
        return len(self.new_files)

    @property
    def duplicate_count(self) -> int:
        return len(self.duplicate_files)

    @property
    def failed_count(self) -> int:
        return len(self.failed_files)


class InboxScanner:
    def __init__(self, inbox_dir: str | Path, file_repository: FileRepository) -> None:
        self.inbox_dir = Path(inbox_dir)
        self.file_repository = file_repository

    def scan(self, *, now_utc: str | None = None) -> InboxScanResult:
        now = now_utc or utc_now_iso()
        new_files: list[FileRecord] = []
        duplicate_files: list[FileRecord] = []
        failed_files: list[ScanFailure] = []

        if not self.inbox_dir.exists():
            self.inbox_dir.mkdir(parents=True, exist_ok=True)

        for pdf_path in self._iter_pdf_paths():
            try:
                file_hash = sha256_file(pdf_path)
                file_size = pdf_path.stat().st_size
                existing_file = self.file_repository.get_by_hash(file_hash)
                if existing_file:
                    self.file_repository.refresh_seen(
                        existing_file.id,
                        str(pdf_path),
                        file_size,
                        now,
                    )
                    refreshed = self.file_repository.get_by_id(existing_file.id)
                    duplicate_files.append(refreshed or existing_file)
                    continue

                created_file = self.file_repository.create_seen_file(
                    source_type=SourceType.LOCAL_INBOX.value,
                    original_filename=pdf_path.name,
                    normalized_filename=normalize_filename(pdf_path.name),
                    file_path=str(pdf_path),
                    file_hash=file_hash,
                    file_size=file_size,
                    last_seen_at=now,
                )
                new_files.append(created_file)
            except Exception as exc:  # pragma: no cover - exact OS failures are platform-dependent
                failed_files.append(ScanFailure(path=str(pdf_path), error_message=str(exc)))

        return InboxScanResult(
            new_files=new_files,
            duplicate_files=duplicate_files,
            failed_files=failed_files,
        )

    def _iter_pdf_paths(self) -> list[Path]:
        return sorted(
            (path for path in self.inbox_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".pdf"),
            key=lambda path: str(path).lower(),
        )
