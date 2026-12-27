"""Page-wise text extraction with PyMuPDF.

Two things matter here and both are easy to get wrong:

1. The physical PDF page number must survive to the citation. A printed page
   number on the paper ("Page 12") can differ from the PDF page index when a
   cover or contents pages are unnumbered. We store the physical page (1-based)
   and also try to read a printed number, keeping them separate.
2. A page that yields no text is either blank or a scan. We report both rather
   than pretending the document is complete. OCR is out of scope for v1.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import fitz

from .document_loader import DocumentError

_MIN_CHARS = 40
_PRINTED_PAGE_RE = re.compile(r"^\s*(?:page\s*)?(\d{1,4})\s*$", re.IGNORECASE | re.MULTILINE)


@dataclass
class PageText:
    page_number: int  # physical, 1-based
    text: str
    char_count: int
    is_empty: bool
    likely_scanned: bool
    printed_page: int | None = None


@dataclass
class ExtractionResult:
    pages: list[PageText] = field(default_factory=list)
    empty_pages: list[int] = field(default_factory=list)
    scanned_pages: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def total_chars(self) -> int:
        return sum(p.char_count for p in self.pages)


def _printed_page_number(text: str) -> int | None:
    """Best-effort read of a printed page number from the last lines of a page."""
    tail = "\n".join(text.strip().splitlines()[-3:])
    match = _PRINTED_PAGE_RE.search(tail)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return None
    return None


def extract_pages(pdf_path: str, max_pages: int | None = None) -> ExtractionResult:
    """Extract text for every page. Never discards a page silently."""
    result = ExtractionResult()
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        raise DocumentError(f"Could not open PDF for extraction: {exc}") from exc

    try:
        limit = doc.page_count if max_pages is None else min(max_pages, doc.page_count)
        for index in range(limit):
            try:
                page = doc.load_page(index)
                text = page.get_text("text") or ""
                images = page.get_images(full=True)
            except Exception as exc:  # one bad page must not kill the document
                result.warnings.append(f"Page {index + 1}: extraction failed ({exc})")
                result.pages.append(PageText(index + 1, "", 0, True, False))
                result.empty_pages.append(index + 1)
                continue

            stripped = text.strip()
            char_count = len(stripped)
            is_empty = char_count < _MIN_CHARS
            likely_scanned = is_empty and len(images) > 0
            if is_empty:
                result.empty_pages.append(index + 1)
            if likely_scanned:
                result.scanned_pages.append(index + 1)

            result.pages.append(
                PageText(
                    page_number=index + 1,
                    text=text,
                    char_count=char_count,
                    is_empty=is_empty,
                    likely_scanned=likely_scanned,
                    printed_page=_printed_page_number(text) if not is_empty else None,
                )
            )
    finally:
        doc.close()

    if result.scanned_pages:
        result.warnings.append(
            f"{len(result.scanned_pages)} page(s) look like scans and were not OCRed: "
            + ", ".join(str(p) for p in result.scanned_pages[:20])
        )
    return result
