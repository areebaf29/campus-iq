"""Retrieval layer."""
from .embeddings import (
    EmbeddingError,
    EmbeddingModel,
    LlamaCppEmbedder,
    OllamaEmbedder,
    build_embedder,
    normalize,
)
from .retriever import Retrieved, Retriever
from .vector_store import FaissVectorStore, VectorStoreError

__all__ = [
    "EmbeddingError",
    "EmbeddingModel",
    "FaissVectorStore",
    "LlamaCppEmbedder",
    "OllamaEmbedder",
    "Retrieved",
    "Retriever",
    "VectorStoreError",
    "build_embedder",
    "normalize",
]
