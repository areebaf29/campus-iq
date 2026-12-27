"""Ingestion layer: validation, extraction, cleaning, chunking."""
from .chunking import Chunk, approx_tokens, chunk_pages
from .document_loader import DocumentError, DocumentInfo, validate_pdf
from .text_cleaner import clean_page_text, clean_pages, strip_repeated_margins
from .text_extractor import ExtractionResult, PageText, extract_pages

__all__ = [
    "Chunk",
    "DocumentError",
    "DocumentInfo",
    "ExtractionResult",
    "PageText",
    "approx_tokens",
    "chunk_pages",
    "clean_page_text",
    "clean_pages",
    "extract_pages",
    "strip_repeated_margins",
    "validate_pdf",
]
