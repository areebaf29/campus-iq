"""Retrieval: embed the query, search FAISS, return evidence with page numbers."""
from __future__ import annotations

from dataclasses import dataclass

from ..ingestion.chunking import Chunk
from .embeddings import EmbeddingModel
from .vector_store import FaissVectorStore


@dataclass
class Retrieved:
    chunk: Chunk
    score: float

    @property
    def page(self) -> int:
        return self.chunk.page


class Retriever:
    def __init__(self, store: FaissVectorStore, embedder: EmbeddingModel, top_k: int = 5) -> None:
        self.store = store
        self.embedder = embedder
        self.top_k = top_k

    def retrieve(self, question: str, top_k: int | None = None) -> list[Retrieved]:
        k = top_k or self.top_k
        query_vector = self.embedder.embed_query(question)
        return [Retrieved(chunk=chunk, score=score) for chunk, score in self.store.search(query_vector, k)]

    def top_score(self, results: list[Retrieved]) -> float:
        return results[0].score if results else 0.0
