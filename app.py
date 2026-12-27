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


ui.header()

# ---------------------------------------------------------------- sidebar status
with st.sidebar:
    st.subheader("System status")
    runtime = None
    try:
        runtime = _runtime()
    except Exception as exc:  # noqa: BLE001 - surfaced to the user, not hidden
        st.error(f"Inference runtime could not start: {exc}")

    runtime_ok = _runtime_ok(runtime) if runtime else False
    st.markdown(
        ui.status_pill("Model", runtime_ok)
        + " "
        + ui.status_pill("Embeddings", True if STATE.index_dir else False),
        unsafe_allow_html=True,
    )
    st.caption(f"Runtime: {getattr(runtime, 'name', 'not configured')} · model: {SETTINGS.model_tag}")
    st.caption("Network: CampusIQ never sends document text to an external service.")

    mem = system_memory_mb()
    if mem:
        st.metric("Machine memory available", f"{mem['available_mb']/1024:.1f} GB")

    if STATE.index_dir:
        st.success(f"Index loaded: {Path(STATE.index_dir).name}")
    if st.button("Clear conversation", use_container_width=True):
        STATE.messages = []
        st.rerun()

# ------------------------------------------------------------------- upload step
st.subheader("1 · Document")
uploaded = st.file_uploader("Upload a PDF (40 pages or more)", type=["pdf"])

col_build, col_info = st.columns([1, 2])
with col_build:
    build_clicked = st.button("Process document", type="primary", disabled=uploaded is None)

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
    with col_info:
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

# ---------------------------------------------------------------------- question
st.subheader("2 · Ask the document")

if STATE.index_dir and STATE.generator is None:
    try:
        STATE.generator = load_system(STATE.index_dir, SETTINGS, runtime=runtime, embedder=_embedder())
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load the index: {exc}")

question = st.chat_input("Ask a question about the document")

for message in STATE.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.write(message["content"])
        else:
            ui.render_answer(message["result"])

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
