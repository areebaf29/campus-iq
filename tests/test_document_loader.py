"""Document loader and extraction tests using PDFs generated in the test itself."""
from __future__ import annotations

import fitz
import pytest

from campusiq.ingestion.document_loader import DocumentError, validate_pdf
from campusiq.ingestion.text_extractor import extract_pages


def make_pdf(path, pages: int = 3, text: str = "Course code 21ADT201 Artificial Intelligence credits 3 theory 30 marks 70") -> str:
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return str(path)


def make_blank_pdf(path, pages: int = 3) -> str:
    doc = fitz.open()
    for _ in range(pages):
        doc.new_page()
    doc.save(str(path))
    doc.close()
    return str(path)


def test_accepts_valid_pdf(tmp_path):
    path = make_pdf(tmp_path / "ok.pdf", pages=2)
    info = validate_pdf(path)
    assert info.page_count == 2
    assert info.name == "ok.pdf"


def test_rejects_non_pdf(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with pytest.raises(DocumentError):
        validate_pdf(path)


def test_rejects_missing_file(tmp_path):
    with pytest.raises(DocumentError):
        validate_pdf(tmp_path / "nope.pdf")


def test_rejects_empty_file(tmp_path):
    path = tmp_path / "empty.pdf"
    path.write_bytes(b"")
    with pytest.raises(DocumentError):
        validate_pdf(path)


def test_rejects_too_few_pages(tmp_path):
    path = make_pdf(tmp_path / "short.pdf", pages=2)
    with pytest.raises(DocumentError):
        validate_pdf(path, min_pages=10)


def test_rejects_garbage_pdf(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4 not really a pdf")
    with pytest.raises(DocumentError):
        validate_pdf(path)


def test_extracts_one_entry_per_page(tmp_path):
    path = make_pdf(tmp_path / "ok.pdf", pages=4)
    result = extract_pages(path)
    assert len(result.pages) == 4
    assert [p.page_number for p in result.pages] == [1, 2, 3, 4]
    assert all(p.text.strip() for p in result.pages)
    assert any("21ADT201" in p.text for p in result.pages)
    assert result.empty_pages == []


def test_blank_pages_are_reported_not_dropped(tmp_path):
    path = make_blank_pdf(tmp_path / "blank.pdf", pages=3)
    result = extract_pages(path)
    assert len(result.pages) == 3
    assert result.empty_pages == [1, 2, 3]
    assert all(p.is_empty for p in result.pages)
