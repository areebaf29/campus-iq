"""Embedding models behind one interface.

Two adapters ship: Ollama (the locked default, used with `nomic-embed-text`) and
a llama.cpp CPU adapter that loads the same Nomic embedding model from a GGUF
file. The interface exists so retrieval never imports a runtime directly.
"""
from __future__ import annotations

from typing import Protocol, Sequence

import numpy as np
import requests

# Nomic v1.5 expects task prefixes; without them retrieval quality drops.
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


class EmbeddingError(Exception):
    """Raised when embeddings cannot be produced."""


class EmbeddingModel(Protocol):
    model_name: str
    dim: int | None

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


def normalize(matrix: np.ndarray) -> np.ndarray:
    """L2-normalise rows so inner product equals cosine similarity."""
    if matrix.ndim == 1:
        matrix = matrix.reshape(1, -1)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class OllamaEmbedder:
    """Embeddings from a local Ollama server (`/api/embed`)."""

    def __init__(
        self,
        model: str = "nomic-embed-text",
        host: str = "http://127.0.0.1:11434",
        timeout: int = 120,
        batch_size: int = 16,
        use_prefixes: bool = True,
    ) -> None:
        self.model_name = model
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.batch_size = batch_size
        self.use_prefixes = use_prefixes
        self.dim: int | None = None

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            response = requests.post(
                f"{self.host}/api/embed",
                json={"model": self.model_name, "input": list(texts)},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise EmbeddingError(f"Ollama embedding call failed: {exc}") from exc
        payload = response.json()
        embeddings = payload.get("embeddings")
        if not embeddings:
            raise EmbeddingError("Ollama returned no embeddings")
        return embeddings

    def _run(self, texts: Sequence[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            vectors.extend(self._embed_batch(texts[start : start + self.batch_size]))
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(texts):
            raise EmbeddingError("Embedding count does not match input count")
        if self.dim is None:
            self.dim = int(matrix.shape[1])
        elif matrix.shape[1] != self.dim:
            raise EmbeddingError(
                f"Embedding dimension changed mid-run: {matrix.shape[1]} != {self.dim}"
            )
        return matrix

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        payload = [f"{DOC_PREFIX}{t}" if self.use_prefixes else t for t in texts]
        return normalize(self._run(payload))

    def embed_query(self, text: str) -> np.ndarray:
        payload = f"{QUERY_PREFIX}{text}" if self.use_prefixes else text
        return normalize(self._run([payload]))[0]


class LlamaCppEmbedder:
    """Embeddings from a GGUF embedding model through llama.cpp (CPU only)."""

    def __init__(
        self,
        model_path: str,
        n_threads: int = 2,
        batch_size: int = 8,
        n_ctx: int = 512,
        use_prefixes: bool = True,
    ) -> None:
        from llama_cpp import Llama  # imported lazily: optional dependency

        self.model_name = f"llama.cpp:{model_path.split('/')[-1]}"
        self._llm = Llama(
            model_path=model_path,
            embedding=True,
            n_ctx=n_ctx,
            n_batch=n_ctx,
            n_threads=n_threads,
            verbose=False,
        )
        self.batch_size = batch_size
        self.use_prefixes = use_prefixes
        self.dim: int | None = None

    def _run(self, texts: Sequence[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = list(texts[start : start + self.batch_size])
            try:
                result = self._llm.create_embedding(input=batch)
            except Exception as exc:
                raise EmbeddingError(f"llama.cpp embedding call failed: {exc}") from exc
            vectors.extend(item["embedding"] for item in result["data"])
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(texts):
            raise EmbeddingError("Embedding count does not match input count")
        if self.dim is None:
            self.dim = int(matrix.shape[1])
        elif matrix.shape[1] != self.dim:
            raise EmbeddingError("Embedding dimension changed mid-run")
        return matrix

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        payload = [f"{DOC_PREFIX}{t}" if self.use_prefixes else t for t in texts]
        return normalize(self._run(payload))

    def embed_query(self, text: str) -> np.ndarray:
        payload = f"{QUERY_PREFIX}{text}" if self.use_prefixes else text
        return normalize(self._run([payload]))[0]


def build_embedder(kind: str = "ollama", **kwargs) -> EmbeddingModel:
    """Factory so callers never branch on the runtime themselves."""
    if kind == "ollama":
        return OllamaEmbedder(**kwargs)
    if kind in {"llamacpp", "llama.cpp"}:
        return LlamaCppEmbedder(**kwargs)
    raise ValueError(f"Unknown embedder kind: {kind}")
