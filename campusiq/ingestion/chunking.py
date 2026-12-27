"""Token-aware chunking that never loses the page a chunk came from.

Token counts are approximated with a whitespace/punctuation tokeniser. It is
close to a BPE count on English academic prose and, more importantly, it is
consistent between the baseline and the experiment, which is what a controlled
comparison needs. This is stated in docs/limitations.md rather than hidden.

Chunks are built inside a single page. A chunk never spans two pages, because a
citation must point at exactly one page.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

from .text_extractor import PageText

_TOKEN_RE = re.compile(r"\w+|[^\w\s]")


def approx_tokens(text: str) -> int:
    """Approximate token count (words + punctuation marks)."""
    return len(_TOKEN_RE.findall(text))


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_name: str
    page: int
    position: int
    text: str
    token_count: int

    def to_dict(self) -> dict:
        return asdict(self)


def _windows(tokens: list[str], size: int, overlap: int) -> list[list[str]]:
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be >= 0 and < chunk size")
    step = size - overlap
    windows = [tokens[i : i + size] for i in range(0, max(len(tokens), 1), step)]
    return [w for w in windows if w]


def chunk_pages(
    pages: list[PageText],
    doc_id: str,
    doc_name: str,
    chunk_size: int = 500,
    overlap: int = 100,
) -> list[Chunk]:
    """Split cleaned pages into overlapping token windows with page metadata."""
    chunks: list[Chunk] = []
    for page in pages:
        if not page.text or page.is_empty:
            continue
        tokens = page.text.split()
        if not tokens:
            continue
        for position, window in enumerate(_windows(tokens, chunk_size, overlap)):
            text = " ".join(window).strip()
            if not text:
                continue
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}-p{page.page_number}-c{position}",
                    doc_id=doc_id,
                    doc_name=doc_name,
                    page=page.page_number,
                    position=position,
                    text=text,
                    token_count=approx_tokens(text),
                )
            )
    return chunks
