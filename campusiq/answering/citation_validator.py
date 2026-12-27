"""Citation extraction and validation.

An answer is only trusted if the page numbers it cites actually appear in the
evidence that was retrieved. This module measures that separately from answer
correctness, because a right answer with a wrong page is still a failure for an
institutional user who wants to check the source.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..retrieval.retriever import Retrieved

# [p.12] [p 12] [page 12] (p.12) [pp.12-13] -> first page of a range
_PAGE_PATTERNS = [
    re.compile(r"\[\s*p(?:p)?\.?\s*(\d{1,4})(?:\s*[-\u2013]\s*\d{1,4})?\s*\]", re.IGNORECASE),
    re.compile(r"\[\s*page\s*(\d{1,4})(?:\s*[-\u2013]\s*\d{1,4})?\s*\]", re.IGNORECASE),
    re.compile(r"\(\s*p\.?\s*(\d{1,4})\s*\)", re.IGNORECASE),
]
# Passage IDs the model may cite instead of pages, e.g. [S2]
_SOURCE_PATTERNS = [re.compile(r"\[\s*S(\d{1,2})\s*\]")]


@dataclass
class CitationReport:
    cited_pages: list[int] = field(default_factory=list)
    valid_pages: list[int] = field(default_factory=list)
    invalid_pages: list[int] = field(default_factory=list)
    cited_sources: list[int] = field(default_factory=list)
    has_citation: bool = False
    has_valid_citation: bool = False

    def to_dict(self) -> dict:
        return {
            "cited_pages": self.cited_pages,
            "valid_pages": self.valid_pages,
            "invalid_pages": self.invalid_pages,
            "cited_sources": self.cited_sources,
            "has_citation": self.has_citation,
            "has_valid_citation": self.has_valid_citation,
        }


def extract_cited_pages(answer: str) -> list[int]:
    pages: list[int] = []
    for pattern in _PAGE_PATTERNS:
        for match in pattern.finditer(answer or ""):
            try:
                pages.append(int(match.group(1)))
            except (TypeError, ValueError):
                continue
    return pages


def extract_cited_sources(answer: str) -> list[int]:
    sources: list[int] = []
    for pattern in _SOURCE_PATTERNS:
        for match in pattern.finditer(answer or ""):
            try:
                sources.append(int(match.group(1)))
            except (TypeError, ValueError):
                continue
    return sources


def validate_citations(answer: str, retrieved: list[Retrieved]) -> CitationReport:
    """Split the cited pages into ones that were actually retrieved and ones that were not."""
    allowed_pages = {item.chunk.page for item in retrieved}
    cited = extract_cited_pages(answer)
    sources = extract_cited_sources(answer)

    # A citation to [S2] is a citation to the page of that passage.
    for source_index in sources:
        if 1 <= source_index <= len(retrieved):
            cited.append(retrieved[source_index - 1].chunk.page)

    unique_cited = sorted(set(cited))
    valid = [page for page in unique_cited if page in allowed_pages]
    invalid = [page for page in unique_cited if page not in allowed_pages]

    return CitationReport(
        cited_pages=unique_cited,
        valid_pages=valid,
        invalid_pages=invalid,
        cited_sources=sorted(set(sources)),
        has_citation=bool(unique_cited),
        has_valid_citation=bool(valid),
    )
