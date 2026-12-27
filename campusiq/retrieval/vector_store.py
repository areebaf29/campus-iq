"""FAISS vector store with on-disk persistence.

Inner-product index over L2-normalised vectors = cosine similarity. Similarity
scores are retrieval scores; they are never presented to a user as calibrated
confidence.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import faiss
import numpy as np

from ..ingestion.chunking import Chunk


class VectorStoreError(Exception):
    """Raised when an index cannot be built, saved or loaded."""


class FaissVectorStore:
    def __init__(self, dim: int) -> None:
        if dim <= 0:
            raise VectorStoreError("Embedding dimension must be positive")
        self.dim = dim
        self.index = faiss.IndexFlatIP(dim)
        self.chunks: list[Chunk] = []
        self.meta: dict = {}

    # ------------------------------------------------------------------ build
    def add(self, vectors: np.ndarray, chunks: Sequence[Chunk]) -> None:
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[1] != self.dim:
            raise VectorStoreError(
                f"Vector matrix must be (n, {self.dim}), got {vectors.shape}"
            )
        if vectors.shape[0] != len(chunks):
            raise VectorStoreError("Vector count does not match chunk count")
        self.index.add(vectors)
        self.chunks.extend(chunks)

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[tuple[Chunk, float]]:
        if self.index.ntotal == 0:
            return []
        query = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        if query.shape[1] != self.dim:
            raise VectorStoreError("Query dimension does not match index dimension")
        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query, k)
        results: list[tuple[Chunk, float]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            results.append((self.chunks[idx], float(score)))
        return results

    # ------------------------------------------------------------ persistence
    def save(self, directory: str | Path) -> Path:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(directory / "index.faiss"))
        with (directory / "chunks.jsonl").open("w", encoding="utf-8") as handle:
            for chunk in self.chunks:
                handle.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")
        meta = {**self.meta, "dim": self.dim, "chunk_count": len(self.chunks)}
        (directory / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return directory

    @classmethod
    def load(cls, directory: str | Path) -> "FaissVectorStore":
        directory = Path(directory)
        index_path = directory / "index.faiss"
        chunks_path = directory / "chunks.jsonl"
        meta_path = directory / "meta.json"
        if not index_path.exists() or not chunks_path.exists():
            raise VectorStoreError(f"No index found in {directory}")

        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        index = faiss.read_index(str(index_path))
        store = cls(dim=index.d)
        store.index = index
        store.meta = meta
        with chunks_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    store.chunks.append(Chunk(**json.loads(line)))

        if len(store.chunks) != index.ntotal:
            raise VectorStoreError(
                f"Index/chunk mismatch: {index.ntotal} vectors vs {len(store.chunks)} chunks"
            )
        return store
