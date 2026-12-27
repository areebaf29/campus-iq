"""PDF validation and loading.

The loader is the only place that decides whether a file is acceptable input.
It never silently swallows a failure: every rejected file raises a typed error
with a human readable message, which the UI shows to the user.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF


class DocumentError(Exception):
    """Raised when a file cannot be used as a CampusIQ document."""


@dataclass(frozen=True)
class DocumentInfo:
    path: str
    name: str
    page_count: int
    metadata: dict
    size_bytes: int


def validate_pdf(path: str | Path, min_pages: int = 1) -> DocumentInfo:
    """Validate a PDF and return its basic facts.

    Raises DocumentError with a specific reason instead of returning None.
    """
    p = Path(path)
    if not p.exists():
        raise DocumentError(f"File not found: {p}")
    if p.suffix.lower() != ".pdf":
        raise DocumentError(f"Only PDF files are supported, got '{p.suffix}'")
    if p.stat().st_size == 0:
        raise DocumentError("File is empty (0 bytes)")

    try:
        with fitz.open(p) as doc:
            if doc.is_encrypted and not doc.authenticate(""):
                raise DocumentError("PDF is password protected")
            page_count = doc.page_count
            meta = dict(doc.metadata or {})
    except DocumentError:
        raise
    except Exception as exc:  # malformed file, unsupported version, ...
        raise DocumentError(f"Could not open PDF: {exc}") from exc

    if page_count == 0:
        raise DocumentError("PDF has no pages")
    if page_count < min_pages:
        raise DocumentError(
            f"PDF has {page_count} pages, but this build requires at least {min_pages}"
        )

    return DocumentInfo(
        path=str(p.resolve()),
        name=p.name,
        page_count=page_count,
        metadata=meta,
        size_bytes=p.stat().st_size,
    )
