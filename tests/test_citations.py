"""Citation validation tests. A wrong page must never be reported as verified."""
from __future__ import annotations

from campusiq.answering.citation_validator import (
    extract_cited_pages,
    extract_cited_sources,
    validate_citations,
)
from campusiq.ingestion.chunking import Chunk
from campusiq.retrieval.retriever import Retrieved


def make_retrieved(pages: list[int]) -> list[Retrieved]:
    return [
        Retrieved(
            chunk=Chunk(
                chunk_id=f"d-p{page}-c0",
                doc_id="d",
                doc_name="doc.pdf",
                page=page,
                position=0,
                text=f"text on page {page}",
                token_count=4,
            ),
            score=0.8 - 0.01 * index,
        )
        for index, page in enumerate(pages)
    ]


def test_extracts_bracket_page_formats():
    answer = "Credits total 163 [p.12]. Labs start in semester 3 [p 24]."
    assert extract_cited_pages(answer) == [12, 24]


def test_extracts_page_word_form():
    assert extract_cited_pages("See [page 7] for the scheme.") == [7]


def test_range_takes_first_page():
    assert extract_cited_pages("Courses listed [pp.31-34].") == [31]


def test_no_citation_returns_empty():
    assert extract_cited_pages("There is no citation here.") == []


def test_source_marker_resolves_to_page():
    retrieved = make_retrieved([11, 27])
    report = validate_citations("The answer is [S2].", retrieved)
    assert report.cited_sources == [2]
    assert 27 in report.cited_pages
    assert report.has_valid_citation


def test_invalid_page_is_flagged():
    retrieved = make_retrieved([11, 27])
    report = validate_citations("This is stated on [p.99].", retrieved)
    assert report.invalid_pages == [99]
    assert report.valid_pages == []
    assert not report.has_valid_citation


def test_mixed_citations_split_correctly():
    retrieved = make_retrieved([11, 27])
    report = validate_citations("Fact one [p.11] and fact two [p.99].", retrieved)
    assert report.valid_pages == [11]
    assert report.invalid_pages == [99]
    assert report.has_valid_citation


def test_source_index_out_of_range_is_ignored():
    retrieved = make_retrieved([11])
    assert extract_cited_sources("see [S7]") == [7]
    report = validate_citations("see [S7]", retrieved)
    assert report.cited_pages == []
