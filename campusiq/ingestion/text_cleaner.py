"""Text cleaning that removes extraction noise but keeps academic meaning.

Deliberately conservative: syllabus tables, course codes, credit numbers and
list markers are the evidence a reviewer will ask about, so nothing numeric or
structural is thrown away. Only layout artefacts are touched.
"""
from __future__ import annotations

import re
from collections import Counter

from .text_extractor import PageText

_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_SOFT_WRAP = re.compile(r"(?<=[a-z,;])\n(?=[a-z])")
_MULTI_SPACE = re.compile(r"[ \t]{2,}")
_MULTI_BLANK = re.compile(r"\n{3,}")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean_page_text(text: str) -> str:
    """Normalise one page of extracted text."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL.sub("", text)
    text = text.replace("\ufb01", "fi").replace("\ufb02", "fl")  # ligatures
    text = _HYPHEN_BREAK.sub(r"\1\2", text)  # "learn-\ning" -> "learning"
    text = _SOFT_WRAP.sub(" ", text)  # join wrapped prose lines
    text = _MULTI_SPACE.sub(" ", text)
    text = _MULTI_BLANK.sub("\n\n", text)
    return text.strip()


def _candidate_margin_lines(pages: list[PageText]) -> Counter:
    """Lines that repeat on many pages are headers/footers, not content."""
    counter: Counter = Counter()
    for page in pages:
        for line in page.text.splitlines():
            line = line.strip()
            if 3 <= len(line) <= 90:
                counter[line] += 1
    return counter


def strip_repeated_margins(pages: list[PageText], threshold: float = 0.4) -> list[PageText]:
    """Remove running headers/footers that repeat on more than `threshold` pages."""
    if len(pages) < 4:
        return pages
    counter = _candidate_margin_lines(pages)
    cutoff = max(3, int(len(pages) * threshold))
    repeated = {line for line, count in counter.items() if count >= cutoff}
    if not repeated:
        return pages

    cleaned: list[PageText] = []
    for page in pages:
        lines = [ln for ln in page.text.splitlines() if ln.strip() not in repeated]
        cleaned.append(
            PageText(
                page_number=page.page_number,
                text="\n".join(lines),
                char_count=len("\n".join(lines).strip()),
                is_empty=page.is_empty,
                likely_scanned=page.likely_scanned,
                printed_page=page.printed_page,
            )
        )
    return cleaned


def clean_pages(pages: list[PageText]) -> list[PageText]:
    """Full cleaning pass: margins first, then per-page normalisation."""
    stripped = strip_repeated_margins(pages)
    out: list[PageText] = []
    for page in stripped:
        text = clean_page_text(page.text)
        out.append(
            PageText(
                page_number=page.page_number,
                text=text,
                char_count=len(text),
                is_empty=page.is_empty or len(text) < 40,
                likely_scanned=page.likely_scanned,
                printed_page=page.printed_page,
            )
        )
    return out
