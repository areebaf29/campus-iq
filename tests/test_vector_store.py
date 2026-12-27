"""Vector store tests with synthetic vectors (no model required)."""
from __future__ import annotations

import numpy as np
import pytest

from campusiq.ingestion.chunking import Chunk
from campusiq.retrieval.embeddings import normalize
from campusiq.retrieval.vector_store import FaissVectorStore, VectorStoreError


def make_chunks(n: int) -> list[Chunk]:
    return [
        Chunk(
            chunk_id=f"d-p{i + 1}-c0",
            doc_id="d",
            doc_name="doc.pdf",
            page=i + 1,
            position=0,
            text=f"chunk {i}",
            token_count=2,
        )
        for i in range(n)
    ]


def make_vectors(n: int, dim: int = 8, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return normalize(rng.random((n, dim)).astype(np.float32))


def test_add_and_search_returns_closest_chunk():
    vectors = make_vectors(5)
    chunks = make_chunks(5)
    store = FaissVectorStore(dim=vectors.shape[1])
    store.add(vectors, chunks)
    results = store.search(vectors[2], top_k=1)
    assert len(results) == 1
    assert results[0][0].chunk_id == chunks[2].chunk_id
    assert results[0][1] > 0.99


def test_count_mismatch_rejected():
    store = FaissVectorStore(dim=8)
    with pytest.raises(VectorStoreError):
        store.add(make_vectors(3), make_chunks(2))


def test_wrong_dimension_rejected():
    store = FaissVectorStore(dim=4)
    with pytest.raises(VectorStoreError):
        store.add(make_vectors(3, dim=8), make_chunks(3))


def test_save_and_load_round_trip(tmp_path):
    vectors = make_vectors(4)
    chunks = make_chunks(4)
    store = FaissVectorStore(dim=vectors.shape[1])
    store.add(vectors, chunks)
    store.meta = {"document": "doc.pdf"}
    store.save(tmp_path)

    reloaded = FaissVectorStore.load(tmp_path)
    assert reloaded.index.ntotal == 4
    assert [c.chunk_id for c in reloaded.chunks] == [c.chunk_id for c in chunks]
    assert reloaded.meta["document"] == "doc.pdf"
    assert reloaded.search(vectors[0], top_k=1)[0][0].chunk_id == chunks[0].chunk_id


def test_load_missing_index_raises(tmp_path):
    with pytest.raises(VectorStoreError):
        FaissVectorStore.load(tmp_path)


def test_search_on_empty_index_returns_nothing():
    store = FaissVectorStore(dim=8)
    assert store.search(np.zeros(8, dtype=np.float32), top_k=3) == []
