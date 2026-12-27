"""Text cleaning tests: remove noise, keep meaning."""
from __future__ import annotations

from campusiq.ingestion.text_cleaner import clean_page_text, clean_pages, strip_repeated_margins
from campusiq.ingestion.text_extractor import PageText


def test_hyphenated_line_break_is_joined():
    assert "learning" in clean_page_text("machine learn-\ning models")


def test_wrapped_prose_lines_are_joined():
    out = clean_page_text("the course covers\nlinear algebra")
    assert "covers linear algebra" in out


def test_numbers_and_course_codes_survive():
    text = "21ADT201 Artificial Intelligence 3 0 0 3\nTotal credits 163"
    out = clean_page_text(text)
    assert "21ADT201" in out
    assert "163" in out


def test_repeated_headers_are_removed():
    pages = []
    for index in range(1, 11):
        body = f"Body text of page {index} with real content."
        pages.append(PageText(index, f"ANNA UNIVERSITY REGULATIONS 2021\n{body}", 60, False, False, None))
    cleaned = strip_repeated_margins(pages)
    assert all("ANNA UNIVERSITY REGULATIONS 2021" not in page.text for page in cleaned)
    assert all(f"Body text of page {page.page_number}" in page.text for page in cleaned)


def test_clean_pages_keeps_page_order():
    pages = [
        PageText(1, "first page text that is long enough to matter", 50, False, False, None),
        PageText(2, "second page text that is long enough to matter", 51, False, False, None),
    ]
    cleaned = clean_pages(pages)
    assert [p.page_number for p in cleaned] == [1, 2]


def test_empty_page_stays_flagged():
    pages = [PageText(1, "", 0, True, False, None)]
    assert clean_pages(pages)[0].is_empty
