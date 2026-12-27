"""CampusIQ chat page.

The conversation is the page: questions and answers stack in one column, and the
composer sits at the bottom of the screen with the PDF attach control inside it.
Opened through app.py, which owns navigation.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from campusiq.config import INDEXES_DIR, Settings, ensure_dirs
from campusiq.ingestion.document_loader import DocumentError, validate_pdf
from campusiq.monitoring.audit_log import log_answer
from campusiq.pipeline import build_embedder, build_index, build_runtime, ingest_document, load_system
from campusiq.ui import components as ui

ensure_dirs()

SETTINGS = Settings()
STATE = st.session_state
STATE.setdefault("thread", [])  # [{"role": "user"|"answer"|"note", "content": str, "result": obj}]
STATE.setdefault("generator", None)
STATE.setdefault("doc", None)
STATE.setdefault("index_dir", None)


@st.cache_resource(show_spinner=False)
def _runtime():
    return build_runtime(SETTINGS)


@st.cache_resource(show_spinner=False)
def _embedder():
    return build_embedder(SETTINGS)


def _runtime_ok(runtime) -> bool:
    try:
        return bool(runtime.health_check())
    except Exception:
        return False


@st.cache_resource(show_spinner=False)
def _embeddings_ok() -> bool:
    """One tiny embedding call, so a missing embedding model is reported once."""
    try:
        return bool(len(_embedder().embed_query("health check")))
    except Exception:
        return False


def _find_existing_index(doc_id: str) -> Path | None:
    """Any saved index for this document built with the current chunking settings."""
    for meta_path in sorted(INDEXES_DIR.glob("*/meta.json")):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if (
            meta.get("doc_id") == doc_id
            and meta.get("chunk_size") == SETTINGS.chunk_size
            and meta.get("chunk_overlap") == SETTINGS.chunk_overlap
            and (meta_path.parent / "index.faiss").exists()
        ):
            return meta_path.parent
    return None


def _index_matches(index_dir: Path) -> bool:
    """True when the saved index was built with the chunking settings in use now."""
    meta_path = index_dir / "meta.json"
    if not meta_path.exists():
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return (
        meta.get("chunk_size") == SETTINGS.chunk_size
        and meta.get("chunk_overlap") == SETTINGS.chunk_overlap
    )


def _attach_document(uploaded) -> None:
    """Validate, extract, embed and index one PDF, then report it in the thread."""
    target = Path("data/documents") / uploaded.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(uploaded.getbuffer())
    try:
        validate_pdf(target, min_pages=1)
        with st.spinner("Reading the document and building the index..."):
            bundle = ingest_document(str(target), SETTINGS)
            existing = _find_existing_index(bundle.doc_id)
            index_dir = existing or (INDEXES_DIR / bundle.doc_id)
            # Same document and same chunking settings already indexed: reuse it
            # instead of spending minutes re-embedding identical chunks.
            reuse = existing is not None or (
                (index_dir / "index.faiss").exists() and _index_matches(index_dir)
            )
            if not reuse:
                build_index(
                    bundle,
                    _embedder(),
                    index_dir,
                    extra_meta={
                        "chunk_size": SETTINGS.chunk_size,
                        "chunk_overlap": SETTINGS.chunk_overlap,
                        "runtime": getattr(_runtime(), "name", "unknown"),
                    },
                )
        STATE.index_dir = str(index_dir)
        STATE.doc = bundle.summary()
        STATE.generator = load_system(
            STATE.index_dir, SETTINGS, runtime=_runtime(), embedder=_embedder()
        )
        STATE.thread = []
        scanned = STATE.doc["scanned_pages"]
        STATE.thread.append(
            {
                "role": "file",
                "name": STATE.doc["document"],
                "pages": STATE.doc["pages"],
                "chunks": STATE.doc["chunks"],
            }
        )
        if scanned:
            STATE.thread.append(
                {
                    "role": "note",
                    "content": f"{len(scanned)} page(s) look like scans and were skipped; OCR is not supported in v1.",
                }
            )
    except DocumentError as exc:
        STATE.thread.append({"role": "note", "content": f"That file was not used: {exc}"})
    except Exception as exc:  # noqa: BLE001 - shown to the user, not swallowed
        STATE.thread.append({"role": "note", "content": f"Could not process that file: {exc}"})


def _ask(question: str) -> None:
    if STATE.generator is None:
        STATE.thread.append({"role": "note", "content": "Attach a PDF first, then ask a question."})
        return
    with st.spinner("Looking through the document..."):
        try:
            result = STATE.generator.answer(question)
        except Exception as exc:  # noqa: BLE001
            STATE.thread.append({"role": "note", "content": f"The answer could not be generated: {exc}"})
            return
    STATE.thread.append({"role": "answer", "content": result.answer, "result": result})
    log_answer(
        {
            "question": question,
            "answer": result.answer[:400],
            "abstained": result.abstained,
            "abstain_reason": result.abstain_reason,
            "pages": result.citations.valid_pages,
            "latency_seconds": round(result.latency_seconds, 3),
            "runtime": result.runtime,
        }
    )


ui.header()

runtime = _runtime()
runtime_ok = _runtime_ok(runtime)
embeddings_ok = _embeddings_ok()

with st.sidebar:
    if st.button("New conversation", width="stretch"):
        STATE.thread = []
        st.rerun()

# ------------------------------------------------------------------ the thread
if not STATE.thread:
    ui.empty_state("Attach a PDF and ask a question.")
else:
    for index, message in enumerate(STATE.thread):
        if message["role"] == "user":
            ui.question(message["content"])
        elif message["role"] == "answer":
            ui.render_answer(message["result"])
        elif message["role"] == "file":
            ui.file_card(message["name"], message["pages"], message["chunks"])
        else:
            ui.note(message["content"])

if not runtime_ok:
    ui.notice(
        "The model is not running. Start Ollama and run: ollama pull qwen2.5:1.5b, "
        "then ollama create campusiq-model -f Modelfile. Without Ollama, set CAMPUSIQ_RUNTIME=llamacpp "
        "and CAMPUSIQ_MODEL_PATH to a Qwen2.5-1.5B GGUF file."
    )
if not embeddings_ok:
    ui.notice(
        "Embeddings are unavailable, so documents cannot be indexed. Run: ollama pull nomic-embed-text, "
        "or set CAMPUSIQ_EMBED_BACKEND=llamacpp and CAMPUSIQ_EMBED_PATH to a nomic-embed-text GGUF file."
    )

# ---------------------------------------------------------------- the composer
submission = st.chat_input(
    "Ask a question about the document",
    accept_file=True,
    file_type=["pdf"],
    max_upload_size=80,
)

if submission:
    files = getattr(submission, "files", None) or []
    text = (getattr(submission, "text", "") or "").strip()
    for uploaded in files:
        _attach_document(uploaded)
    if text:
        STATE.thread.append({"role": "user", "content": text})
        _ask(text)
    st.rerun()
