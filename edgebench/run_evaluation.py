"""Run the 25-question EdgeBench set against one configuration.

Design notes that matter for honesty:
* Rows are appended to the CSV as they are produced, so an interrupted run keeps
  its measured rows and resumes where it stopped.
* `--max-seconds` lets a run stop cleanly inside a time budget instead of being
  killed mid-answer.
* Only real measurements are written: latency from perf_counter around the model
  call, memory from the OS, citations parsed from the actual answer text.
* Grading columns (answer_correct, hallucination, notes) are left empty here.
  They are filled by a human reading each answer, in edgebench/grades_*.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from campusiq.config import INDEXES_DIR, Settings, get_settings  # noqa: E402
from campusiq.inference.llamacpp_runtime import LlamaCppRuntime  # noqa: E402
from campusiq.inference.ollama_runtime import OllamaRuntime  # noqa: E402
from campusiq.pipeline import build_embedder, build_index, ingest_document, load_system  # noqa: E402

FIELDS = [
    "run_id",
    "config",
    "question_id",
    "category",
    "question",
    "expected_answer",
    "expected_page",
    "expected_evidence",
    "actual_answer",
    "retrieved_pages",
    "retrieved_chunk_ids",
    "citation_correct",
    "answer_correct",
    "should_abstain",
    "did_abstain",
    "abstain_reason",
    "hallucination",
    "latency_seconds",
    "total_seconds",
    "peak_memory_mb",
    "top_score",
    "output_tokens",
    "runtime",
    "notes",
]

CONFIGS = {
    "baseline": {"chunk_size": 500, "chunk_overlap": 100},
    "improved": {"chunk_size": 800, "chunk_overlap": 150},
}


def load_questions(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def already_done(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["question_id"] for row in csv.DictReader(handle)}


def append_row(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in FIELDS})


def citation_correct_for(expected_page: str, result, should_abstain: bool) -> int:
    """1 when the answer cites the expected page (or abstains when it should)."""
    if should_abstain:
        return 1 if result.abstained else 0
    if not expected_page:
        return 1 if result.citations.has_valid_citation else 0
    try:
        page = int(float(expected_page))
    except (TypeError, ValueError):
        return 1 if result.citations.has_valid_citation else 0
    return 1 if page in result.citations.valid_pages else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run EdgeBench for one configuration")
    parser.add_argument("--config", choices=sorted(CONFIGS), default="baseline")
    parser.add_argument("--questions", default="edgebench/questions.csv")
    parser.add_argument("--out", default=None, help="results CSV path")
    parser.add_argument("--index-dir", default=None)
    parser.add_argument("--pdf", default=None, help="PDF to index if the index is missing")
    parser.add_argument("--build", action="store_true", help="force rebuilding the index")
    parser.add_argument("--limit", type=int, default=0, help="stop after N questions")
    parser.add_argument("--max-seconds", type=float, default=0, help="stop cleanly after N seconds")
    parser.add_argument("--runtime", default=os.getenv("CAMPUSIQ_RUNTIME", "ollama"))
    parser.add_argument("--model-path", default=os.getenv("CAMPUSIQ_MODEL_PATH", ""))
    parser.add_argument("--embed-backend", default=os.getenv("CAMPUSIQ_EMBED_BACKEND", "ollama"))
    parser.add_argument("--embed-path", default=os.getenv("CAMPUSIQ_EMBED_PATH", ""))
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--threads", type=int, default=int(os.getenv("CAMPUSIQ_THREADS", "2")))
    args = parser.parse_args()

    config = CONFIGS[args.config]
    settings = get_settings(
        chunk_size=config["chunk_size"],
        chunk_overlap=config["chunk_overlap"],
        top_k=args.top_k,
    )
    os.environ["CAMPUSIQ_RUNTIME"] = args.runtime
    os.environ["CAMPUSIQ_EMBED_BACKEND"] = args.embed_backend
    if args.model_path:
        os.environ["CAMPUSIQ_MODEL_PATH"] = args.model_path
    if args.embed_path:
        os.environ["CAMPUSIQ_EMBED_PATH"] = args.embed_path
    os.environ["CAMPUSIQ_THREADS"] = str(args.threads)

    out_path = Path(args.out or f"experiments/results/{args.config}.csv")
    index_dir = Path(args.index_dir or INDEXES_DIR / f"{args.config}")

    embedder = build_embedder(settings)

    # --- index -------------------------------------------------------------
    if args.build or not (index_dir / "index.faiss").exists():
        if not args.pdf:
            print(f"No index at {index_dir} and no --pdf given", file=sys.stderr)
            return 2
        started = time.perf_counter()
        bundle = ingest_document(args.pdf, settings)
        build_index(
            bundle,
            embedder,
            index_dir,
            extra_meta={
                "chunk_size": settings.chunk_size,
                "chunk_overlap": settings.chunk_overlap,
                "config": args.config,
            },
        )
        print(
            json.dumps(
                {
                    "index_built": str(index_dir),
                    "chunks": len(bundle.chunks),
                    "pages": bundle.info.page_count,
                    "seconds": round(time.perf_counter() - started, 1),
                    "embedding_model": getattr(embedder, "model_name", "unknown"),
                }
            )
        )

    # --- runtime -----------------------------------------------------------
    if args.runtime.lower() in {"llamacpp", "llama.cpp"}:
        runtime = LlamaCppRuntime(
            model_path=args.model_path,
            num_ctx=settings.num_ctx,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
            n_threads=args.threads,
        )
    else:
        runtime = OllamaRuntime(
            model=settings.model_tag,
            host=settings.ollama_host,
            num_ctx=settings.num_ctx,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
            timeout=settings.request_timeout,
        )

    generator = load_system(index_dir, settings, runtime=runtime, embedder=embedder)
    warm = runtime.generate("Reply with the single word: ready", system="You are a warm-up probe.")
    print(json.dumps({"warmup_seconds": round(warm.latency_seconds, 2), "runtime": runtime.name}))

    questions = load_questions(Path(args.questions))
    done = already_done(out_path)
    run_id = f"{args.config}-{int(time.time())}"
    started = time.perf_counter()
    processed = 0

    for row in questions:
        if row["question_id"] in done:
            continue
        if args.limit and processed >= args.limit:
            break
        if args.max_seconds and (time.perf_counter() - started) > args.max_seconds:
            print(json.dumps({"stopped": "time budget reached", "processed": processed}))
            break

        result = generator.answer(row["question"])
        should_abstain = str(row.get("should_abstain", "")).strip() in {"1", "true", "True", "yes"}
        payload = result.to_dict()
        payload.update(
            {
                "run_id": run_id,
                "config": args.config,
                "question_id": row["question_id"],
                "category": row["category"],
                "question": row["question"],
                "expected_answer": row.get("expected_answer", ""),
                "expected_page": row.get("expected_page", ""),
                "expected_evidence": row.get("expected_evidence", ""),
                "actual_answer": result.answer.replace("\n", " ").strip(),
                "retrieved_pages": "|".join(str(p) for p in payload["retrieved_pages"]),
                "retrieved_chunk_ids": "|".join(payload["retrieved_chunk_ids"]),
                "citation_correct": citation_correct_for(
                    row.get("expected_page", ""), result, should_abstain
                ),
                "should_abstain": 1 if should_abstain else 0,
                "did_abstain": 1 if result.abstained else 0,
                "answer_correct": "",
                "hallucination": "",
                "notes": "",
            }
        )
        append_row(out_path, payload)
        processed += 1
        print(
            json.dumps(
                {
                    "qid": row["question_id"],
                    "category": row["category"],
                    "abstained": result.abstained,
                    "pages": payload["retrieved_pages"],
                    "latency": round(result.latency_seconds, 2),
                    "answer": result.answer[:160],
                }
            ),
            flush=True,
        )

    print(json.dumps({"finished": True, "processed": processed, "out": str(out_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
