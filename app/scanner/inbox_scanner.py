from __future__ import annotations

import json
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
    snapshot_path: str | None = None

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
    def __init__(
        self,
        inbox_dir: str | Path,
        file_repository: FileRepository,
        manifests_dir: str | Path | None = None,
    ) -> None:
        self.inbox_dir = Path(inbox_dir)
        self.file_repository = file_repository
        self.manifests_dir = Path(manifests_dir) if manifests_dir is not None else None

    def scan(self, *, now_utc: str | None = None, write_snapshot: bool = False) -> InboxScanResult:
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

        result = InboxScanResult(
            new_files=new_files,
            duplicate_files=duplicate_files,
            failed_files=failed_files,
        )
        if write_snapshot and self.manifests_dir is not None:
            result = InboxScanResult(
                new_files=new_files,
                duplicate_files=duplicate_files,
                failed_files=failed_files,
                snapshot_path=str(self._write_snapshot(result, now)),
            )
        return result

    def _iter_pdf_paths(self) -> list[Path]:
        return sorted(
            (path for path in self.inbox_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".pdf"),
            key=lambda path: str(path).lower(),
        )

    def _write_snapshot(self, result: InboxScanResult, now_utc: str) -> Path:
        self.manifests_dir.mkdir(parents=True, exist_ok=True)
        filename = f"inbox_scan_{_snapshot_timestamp(now_utc)}.json"
        snapshot_path = self.manifests_dir / filename
        snapshot = {
            "scanned_at": now_utc,
            "counts": {
                "new": result.new_count,
                "duplicate": result.duplicate_count,
                "failed": result.failed_count,
            },
            "new_files": [_file_snapshot(file_record) for file_record in result.new_files],
            "duplicate_files": [_file_snapshot(file_record) for file_record in result.duplicate_files],
            "failed_files": [
                {"path": failure.path, "error_message": failure.error_message}
                for failure in result.failed_files
            ],
        }
        snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        return snapshot_path


def _snapshot_timestamp(now_utc: str) -> str:
    return now_utc.replace(":", "").replace("-", "").replace(".", "").replace("Z", "Z")


def _file_snapshot(file_record: FileRecord) -> dict[str, object]:
    return {
        "file_id": file_record.id,
        "original_filename": file_record.original_filename,
        "normalized_filename": file_record.normalized_filename,
        "file_hash": file_record.file_hash,
        "file_size": file_record.file_size,
        "import_status": file_record.import_status,
        "parse_status": file_record.parse_status,
    }
