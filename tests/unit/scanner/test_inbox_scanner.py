from __future__ import annotations

from app.scanner import InboxScanner
from app.storage import Database
from app.storage.repositories import FileRepository


def test_inbox_scanner_records_new_pdf(tmp_path):
    inbox_dir = tmp_path / "inbox"
    inbox_dir.mkdir()
    (inbox_dir / "Paper One.pdf").write_bytes(b"%PDF-1.4\nfirst paper\n")

    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    repository = FileRepository(database)

    result = InboxScanner(inbox_dir, repository).scan(now_utc="2026-05-01T00:00:00Z")

    assert result.new_count == 1
    assert result.duplicate_count == 0
    assert result.failed_count == 0
    assert repository.count_all() == 1
    assert result.new_files[0].normalized_filename == "Paper One.pdf"
    assert result.new_files[0].import_status == "seen"


def test_inbox_scanner_detects_duplicate_by_hash(tmp_path):
    inbox_dir = tmp_path / "inbox"
    inbox_dir.mkdir()
    duplicate_content = b"%PDF-1.4\nsame content\n"
    (inbox_dir / "first.pdf").write_bytes(duplicate_content)
    (inbox_dir / "nested").mkdir()
    (inbox_dir / "nested" / "second.pdf").write_bytes(duplicate_content)

    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    repository = FileRepository(database)

    first_result = InboxScanner(inbox_dir, repository).scan(now_utc="2026-05-01T00:00:00Z")
    second_result = InboxScanner(inbox_dir, repository).scan(now_utc="2026-05-01T00:01:00Z")

    assert first_result.new_count == 1
    assert first_result.duplicate_count == 1
    assert second_result.new_count == 0
    assert second_result.duplicate_count == 2
    assert repository.count_all() == 1


def test_inbox_scanner_can_write_snapshot(tmp_path):
    inbox_dir = tmp_path / "inbox"
    manifests_dir = tmp_path / "manifests"
    inbox_dir.mkdir()
    (inbox_dir / "Paper One.pdf").write_bytes(b"%PDF-1.4\nfirst paper\n")

    database = Database(tmp_path / "db" / "app.sqlite3")
    database.initialize()
    repository = FileRepository(database)

    result = InboxScanner(inbox_dir, repository, manifests_dir).scan(
        now_utc="2026-05-01T00:00:00Z",
        write_snapshot=True,
    )

    assert result.snapshot_path is not None
    snapshot_path = manifests_dir / "inbox_scan_20260501T000000Z.json"
    assert snapshot_path.exists()
    assert '"new": 1' in snapshot_path.read_text(encoding="utf-8")
