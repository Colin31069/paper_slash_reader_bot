from __future__ import annotations

import pytest

fitz = pytest.importorskip("fitz")

from app.parser.extractor import extract_pdf_content


def test_extract_pdf_content_reads_single_column_fixture(tmp_path):
    pdf_path = tmp_path / "single-column.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "A Fixture Paper", fontsize=18)
    page.insert_text((72, 120), "1 Introduction", fontsize=14)
    page.insert_text(
        (72, 160),
        "This paragraph is original text extracted from a generated test PDF.",
        fontsize=11,
    )
    doc.save(pdf_path)
    doc.close()

    paragraphs, captions, total_pages, title, authors, is_scanned_like, warnings = (
        extract_pdf_content(str(pdf_path), scanned_min_chars_per_page=10)
    )

    assert total_pages == 1
    assert is_scanned_like is False
    assert title == "A Fixture Paper"
    assert authors is None
    assert captions == []
    assert any("original text extracted" in paragraph.text for paragraph in paragraphs)
    assert warnings == []


def test_extract_pdf_content_marks_blank_pdf_as_scanned_like(tmp_path):
    pdf_path = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(pdf_path)
    doc.close()

    paragraphs, captions, total_pages, title, authors, is_scanned_like, warnings = (
        extract_pdf_content(str(pdf_path), scanned_min_chars_per_page=10)
    )

    assert paragraphs == []
    assert captions == []
    assert total_pages == 1
    assert title == "blank"
    assert authors is None
    assert is_scanned_like is True
    assert warnings
