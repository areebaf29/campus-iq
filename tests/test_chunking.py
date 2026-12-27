"""Chunking tests: page metadata, overlap and size bounds."""
from __future__ import annotations

import pytest

from campusiq.ingestion.chunking import approx_tokens, chunk_pages
from campusiq.ingestion.text_extractor import PageText


def make_pages(n_pages: int = 3, words_per_page: int = 400) -> list[PageText]:
    pages = []
    for index in range(1, n_pages + 1):
        text = " ".join(f"word{index}x{i}" for i in range(words_per_page))
        pages.append(PageText(index, text, len(text), False, False, None))
    return pages


def test_chunks_keep_page_numbers():
    pages = make_pages()
    chunks = chunk_pages(pages, doc_id="doc", doc_name="d.pdf", chunk_size=100, overlap=20)
    assert chunks
    assert {c.page for c in chunks} == {1, 2, 3}
    for chunk in chunks:
        assert chunk.doc_id == "doc"
        assert chunk.doc_name == "d.pdf"
        assert chunk.chunk_id.startswith(f"doc-p{chunk.page}-c")


def test_no_chunk_crosses_a_page_boundary():
    pages = make_pages()
    chunks = chunk_pages(pages, doc_id="doc", doc_name="d.pdf", chunk_size=100, overlap=20)
    for chunk in chunks:
        marker = f"word{chunk.page}x"
        others = [f"word{p}x" for p in {1, 2, 3} if p != chunk.page]
        assert marker in chunk.text
        for other in others:
            assert other not in chunk.text


def test_overlap_repeats_text():
    pages = [PageText(1, " ".join(f"w{i}" for i in range(60)), 300, False, False, None)]
    chunks = chunk_pages(pages, doc_id="d", doc_name="d.pdf", chunk_size=20, overlap=5)
    assert len(chunks) >= 3
    first_words = chunks[0].text.split()
    second_words = chunks[1].text.split()
    assert first_words[-5:] == second_words[:5]


def test_chunk_size_is_respected():
    pages = make_pages(1, 200)
    chunks = chunk_pages(pages, doc_id="d", doc_name="d.pdf", chunk_size=50, overlap=10)
    for chunk in chunks:
        assert len(chunk.text.split()) <= 50


def test_invalid_overlap_rejected():
    pages = make_pages(1, 50)
    with pytest.raises(ValueError):
        chunk_pages(pages, doc_id="d", doc_name="d.pdf", chunk_size=20, overlap=20)


def test_empty_pages_are_skipped():
    pages = [
        PageText(1, "", 0, True, False, None),
        PageText(2, "real content here", 17, False, False, None),
    ]
    chunks = chunk_pages(pages, doc_id="d", doc_name="d.pdf", chunk_size=50, overlap=10)
    assert len(chunks) == 1
    assert chunks[0].page == 2


def test_approx_tokens_counts_punctuation():
    assert approx_tokens("hello world") == 2
    assert approx_tokens("hello, world.") == 4
