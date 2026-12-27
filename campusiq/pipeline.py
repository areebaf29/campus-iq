"""Pipeline orchestration: ingest a PDF, build an index, assemble a working system.

This module is the seam between the layers. The Streamlit app and EdgeBench both
call it, so an experiment and a user run the exact same code path.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from .answering.answer_generator import AnswerGenerator
from .config import Settings
from .ingestion.chunking import Chunk, chunk_pages
from .ingestion.document_loader import DocumentInfo, validate_pdf
from .ingestion.text_cleaner import clean_pages
from .ingestion.text_extractor import ExtractionResult, extract_pages
from .inference.base_runtime import ModelRuntime
from .inference.llamacpp_runtime import LlamaCppRuntime
from .inference.ollama_runtime import OllamaRuntime
from .retrieval.embeddings import EmbeddingModel, LlamaCppEmbedder, OllamaEmbedder
from .retrieval.retriever import Retriever
from .retrieval.vector_store import FaissVectorStore


@dataclass
class IngestionBundle:
    info: DocumentInfo
    extraction: ExtractionResult
    chunks: list[Chunk]
    doc_id: str

    def summary(self) -> dict:
        return {
            "document": self.info.name,
            "doc_id": self.doc_id,
            "pages": self.info.page_count,
            "pages_with_text": sum(1 for p in self.extraction.pages if not p.is_empty),
            "empty_pages": self.extraction.empty_pages,
            "scanned_pages": self.extraction.scanned_pages,
            "chunks": len(self.chunks),
            "warnings": self.extraction.warnings,
        }


def document_id(pdf_path: str) -> str:
    digest = hashlib.sha1(Path(pdf_path).read_bytes()[: 2 * 1024 * 1024]).hexdigest()
    return digest[:10]


def ingest_document(pdf_path: str, settings: Settings | None = None) -> IngestionBundle:
    """Validate, extract, clean and chunk one PDF. No network, no model."""
    settings = settings or Settings()
    info = validate_pdf(pdf_path, min_pages=1)
    extraction = extract_pages(info.path)
    cleaned = clean_pages(extraction.pages)
    doc_id = document_id(info.path)
    chunks = chunk_pages(
        cleaned,
        doc_id=doc_id,
        doc_name=info.name,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    if not chunks:
        raise ValueError(
            "No text chunks were produced. The PDF may be scanned images only; OCR is not supported in v1."
        )
    return IngestionBundle(info=info, extraction=extraction, chunks=chunks, doc_id=doc_id)


def build_index(
    bundle: IngestionBundle,
    embedder: EmbeddingModel,
    out_dir: str | Path,
    extra_meta: dict | None = None,
) -> FaissVectorStore:
    """Embed every chunk and persist a FAISS index next to its chunk metadata."""
    texts = [chunk.text for chunk in bundle.chunks]
    vectors = embedder.embed_documents(texts)
    store = FaissVectorStore(dim=vectors.shape[1])
    store.add(vectors, bundle.chunks)
    store.meta = {
        "doc_id": bundle.doc_id,
        "document": bundle.info.name,
        "pages": bundle.info.page_count,
        "embedding_model": getattr(embedder, "model_name", "unknown"),
        **(extra_meta or {}),
    }
    store.save(out_dir)
    return store


# --------------------------------------------------------------------- factories
def build_runtime(settings: Settings | None = None) -> ModelRuntime:
    """Ollama when available (locked default), llama.cpp when pointed at a GGUF."""
    settings = settings or Settings()
    kind = os.getenv("CAMPUSIQ_RUNTIME", "ollama").lower()
    if kind in {"llamacpp", "llama.cpp"}:
        path = os.getenv("CAMPUSIQ_MODEL_PATH", "")
        if not path:
            raise RuntimeError("CAMPUSIQ_MODEL_PATH must point at a GGUF file for the llama.cpp runtime")
        return LlamaCppRuntime(
            model_path=path,
            num_ctx=settings.num_ctx,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
            n_threads=int(os.getenv("CAMPUSIQ_THREADS", "2")),
        )
    return OllamaRuntime(
        model=settings.model_tag,
        host=settings.ollama_host,
        num_ctx=settings.num_ctx,
        max_tokens=settings.max_tokens,
        temperature=settings.temperature,
        timeout=settings.request_timeout,
    )


def build_embedder(settings: Settings | None = None) -> EmbeddingModel:
    settings = settings or Settings()
    kind = os.getenv("CAMPUSIQ_EMBED_BACKEND", "ollama").lower()
    if kind in {"llamacpp", "llama.cpp"}:
        path = os.getenv("CAMPUSIQ_EMBED_PATH", "")
        if not path:
            raise RuntimeError("CAMPUSIQ_EMBED_PATH must point at a GGUF embedding model")
        return LlamaCppEmbedder(
            model_path=path,
            n_threads=int(os.getenv("CAMPUSIQ_THREADS", "2")),
            batch_size=settings.embed_batch_size,
        )
    return OllamaEmbedder(
        model=settings.embed_model,
        host=settings.ollama_host,
        batch_size=settings.embed_batch_size,
    )


def load_system(
    index_dir: str | Path,
    settings: Settings | None = None,
    runtime: ModelRuntime | None = None,
    embedder: EmbeddingModel | None = None,
) -> AnswerGenerator:
    """Load a saved index plus a runtime and return a ready AnswerGenerator."""
    settings = settings or Settings()
    store = FaissVectorStore.load(index_dir)
    embedder = embedder or build_embedder(settings)
    runtime = runtime or build_runtime(settings)
    retriever = Retriever(store=store, embedder=embedder, top_k=settings.top_k)
    return AnswerGenerator(retriever=retriever, runtime=runtime, settings=settings)


def save_ingestion_report(bundle: IngestionBundle, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle.summary(), indent=2), encoding="utf-8")
    return path
