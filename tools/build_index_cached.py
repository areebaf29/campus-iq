"""Build a CampusIQ index with resumable embedding batches.

Embedding 70+ chunks on a single CPU core takes longer than one shell call, so
each batch is cached to disk and the builder resumes where it stopped. The
result is identical to build_index(): same chunks, same vectors, same index.

Usage:
  python tools/build_index_cached.py --config baseline --pdf data/documents/osmania_ai_ds.pdf --max-seconds 85
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from campusiq.config import INDEXES_DIR, get_settings  # noqa: E402
from campusiq.pipeline import build_embedder, ingest_document  # noqa: E402
from campusiq.retrieval.vector_store import FaissVectorStore  # noqa: E402

CONFIGS = {"baseline": (500, 100), "improved": (800, 150)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", choices=sorted(CONFIGS), required=True)
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--max-seconds", type=float, default=85)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()

    chunk_size, overlap = CONFIGS[args.config]
    settings = get_settings(chunk_size=chunk_size, chunk_overlap=overlap)
    bundle = ingest_document(args.pdf, settings)
    texts = [chunk.text for chunk in bundle.chunks]

    cache_dir = Path("/tmp/edgewise-embed-cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    vectors_path = cache_dir / f"{args.config}.npy"
    state_path = cache_dir / f"{args.config}.json"

    vectors = np.load(vectors_path) if vectors_path.exists() else None
    done = int(vectors.shape[0]) if vectors is not None else 0
    if vectors is not None and done > len(texts):
        done = 0
        vectors = None

    started = time.perf_counter()
    embedder = build_embedder(settings) if done < len(texts) else None

    while done < len(texts):
        if time.perf_counter() - started > args.max_seconds:
            break
        batch = texts[done : done + args.batch_size]
        batch_vectors = embedder.embed_documents(batch)
        vectors = batch_vectors if vectors is None else np.vstack([vectors, batch_vectors])
        done += len(batch)
        np.save(vectors_path, vectors)
        state_path.write_text(json.dumps({"done": done, "total": len(texts)}), encoding="utf-8")

    if done < len(texts):
        print(json.dumps({"config": args.config, "status": "partial", "embedded": done, "total": len(texts)}))
        return 0

    store = FaissVectorStore(dim=vectors.shape[1])
    store.add(vectors, bundle.chunks)
    store.meta = {
        "doc_id": bundle.doc_id,
        "document": bundle.info.name,
        "pages": bundle.info.page_count,
        "embedding_model": getattr(embedder, "model_name", "nomic-embed-text-v1.5 (GGUF)"),
        "chunk_size": chunk_size,
        "chunk_overlap": overlap,
        "config": args.config,
    }
    out_dir = INDEXES_DIR / args.config
    store.save(out_dir)
    print(
        json.dumps(
            {
                "config": args.config,
                "status": "complete",
                "vectors": store.index.ntotal,
                "chunks": len(bundle.chunks),
                "pages": bundle.info.page_count,
                "index": str(out_dir),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
