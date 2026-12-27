"""CampusIQ — Streamlit application.

Run with:  streamlit run app.py
Everything heavy happens locally: PDF parsing, embeddings, FAISS, generation.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st

from campusiq.answering.answer_generator import AnswerGenerator
from campusiq.config import INDEXES_DIR, Settings, ensure_dirs
from campusiq.ingestion.document_loader import DocumentError, validate_pdf
from campusiq.monitoring.audit_log import log_answer
from campusiq.monitoring.performance import system_memory_mb
from campusiq.pipeline import build_embedder, build_index, build_runtime, ingest_document, load_system
from campusiq.ui import components as ui

st.set_page_config(page_title="CampusIQ · EDGEWISE", layout="wide")
ensure_dirs()

SETTINGS = Settings()
STATE = st.session_state
STATE.setdefault("generator", None)
STATE.setdefault("bundle_summary", None)
STATE.setdefault("messages", [])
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
        vector = _embedder().embed_query("health check")
        return bool(len(vector))
    except Exception:
        return False


ui.header()

# ---------------------------------------------------------------- sidebar status
with st.sidebar:
    runtime = None
    try:
        runtime = _runtime()
    except Exception:  # noqa: BLE001 - reported in the document card, not as a stack trace
        runtime = None

    runtime_ok = _runtime_ok(runtime) if runtime else False
    embeddings_ok = _embeddings_ok()

    if st.button("Clear conversation", width="stretch"):
        STATE.messages = []
        st.rerun()

ui.gap()

# ------------------------------------------------------------------- upload step
with st.container(border=True):
    ui.step_heading("1", "Document", "A PDF of 40 pages or more. Everything below runs on this machine.")
    if not runtime_ok:
        ui.notice(
            "The local model is not running. Start Ollama and run: ollama pull qwen2.5:1.5b, "
            "then ollama create campusiq-model -f Modelfile. Without Ollama, set CAMPUSIQ_RUNTIME=llamacpp "
            "and CAMPUSIQ_MODEL_PATH to a Qwen2.5-1.5B GGUF file."
        )
    if not embeddings_ok:
        ui.notice(
            "Embeddings are unavailable, so documents cannot be indexed. Run: ollama pull nomic-embed-text, "
            "or set CAMPUSIQ_EMBED_BACKEND=llamacpp and CAMPUSIQ_EMBED_PATH to a nomic-embed-text GGUF file."
        )
    uploaded = st.file_uploader("Upload a PDF", type=["pdf"], label_visibility="collapsed")

    col_build, col_info = st.columns([1, 2])
    with col_build:
        build_clicked = st.button("Process document", type="primary", disabled=uploaded is None)
    with col_info:
        if not STATE.bundle_summary:
            st.caption("Nothing processed yet.")

    if build_clicked and uploaded is not None:
        target = Path("data/documents") / uploaded.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(uploaded.getbuffer())
        try:
            with st.spinner("Validating and extracting pages..."):
                info = validate_pdf(target, min_pages=1)
                bundle = ingest_document(str(target), SETTINGS)
            with st.spinner("Embedding chunks and building the FAISS index..."):
                index_dir = INDEXES_DIR / bundle.doc_id
                build_index(
                    bundle,
                    _embedder(),
                    index_dir,
                    extra_meta={
                        "chunk_size": SETTINGS.chunk_size,
                        "chunk_overlap": SETTINGS.chunk_overlap,
                        "runtime": getattr(runtime, "name", "unknown"),
                    },
                )
            STATE.index_dir = str(index_dir)
            STATE.bundle_summary = bundle.summary()
            STATE.messages = []
            STATE.generator = None
        except DocumentError as exc:
            st.error(f"Document rejected: {exc}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Processing failed: {exc}")

    if STATE.bundle_summary:
        summary = STATE.bundle_summary
        st.markdown(
            f"**{summary['document']}** · {summary['pages']} pages · "
            f"{summary['chunks']} chunks · {summary['pages_with_text']} pages with text"
        )
        if summary["scanned_pages"]:
            st.warning(
                "Pages that look like scans (no text layer, OCR not supported in v1): "
                + ", ".join(str(p) for p in summary["scanned_pages"][:15])
            )
        for warning in summary["warnings"][:3]:
            st.caption(warning)

ui.gap()

# ---------------------------------------------------------------------- question
if STATE.index_dir and STATE.generator is None:
    try:
        STATE.generator = load_system(STATE.index_dir, SETTINGS, runtime=runtime, embedder=_embedder())
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load the index: {exc}")

with st.container(border=True):
    ui.step_heading("2", "Ask the document", "Answers come only from the pages above, and say which page they used.")

    for message in STATE.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["content"])
            else:
                ui.render_answer(message["result"])

    if not STATE.messages:
        st.caption("Ask something the document should be able to answer. If it cannot, it says so instead of guessing.")

    question = st.chat_input("Ask a question about the document")

if question:
    if STATE.generator is None:
        st.error("Process a document first.")
    else:
        STATE.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("Retrieving evidence and generating a local answer..."):
                try:
                    result = STATE.generator.answer(question)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Generation failed: {exc}")
                    result = None
            if result is not None:
                ui.render_answer(result)
                STATE.messages.append({"role": "assistant", "content": result.answer, "result": result})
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

ui.gap()
with st.expander("How this works"):
    st.markdown(
        """
1. The PDF is parsed page by page, so every chunk keeps its physical page number.
2. Chunks are embedded locally and stored in a FAISS index on this machine.
3. A question retrieves the closest passages and the local model answers only from them.
4. Every sentence should carry a page citation; pages that were not retrieved are flagged.
5. If the evidence does not answer the question, CampusIQ says so instead of guessing.
        """
    )
