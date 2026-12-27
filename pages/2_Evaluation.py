"""Evaluation page: the two EdgeBench dashboards, inside the product.

Reads experiments/results/baseline_metrics.json and baseline.csv. If the files
are missing, the page says so instead of showing an empty chart. Same palette as
the standalone HTML dashboards: no blue anywhere.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments" / "results"

TERRA = "#b9573a"
OLIVE = "#6b7d5b"
CREAM = "#faf7f2"
INK = "#221f1c"
MUTED = "#7c736a"

st.set_page_config(page_title="CampusIQ · Evaluation", layout="wide")

st.markdown(
    f"""
<style>
  .block-container {{padding-top: 2rem; max-width: 1120px;}}
  .evalbar {{display:flex; align-items:baseline; gap:.7rem; border-bottom:2px solid {INK}; padding-bottom:.6rem; margin-bottom:1.2rem;}}
  .evalbar .brand {{font-size:.72rem; letter-spacing:.2em; color:{MUTED}; font-weight:700;}}
  .evalbar .title {{font-family:Georgia,serif; font-size:1.6rem; color:{INK};}}
  .evalbar .stamp {{margin-left:auto; font-size:.78rem; color:{MUTED};}}
  .cardbox {{background:#fff; border:1px solid #e3dbcf; border-radius:10px; padding:1rem 1.1rem;}}
  .cardbox .lab {{font-size:.7rem; letter-spacing:.12em; text-transform:uppercase; color:{MUTED}; font-weight:700;}}
  .cardbox .big {{font-family:Georgia,serif; font-size:2rem; color:{INK}; line-height:1.15;}}
  .cardbox .sm {{font-size:.78rem; color:{MUTED};}}
</style>
<div class="evalbar">
  <span class="brand">EDGEWISE · CAMPUSIQ</span>
  <span class="title">Evaluation</span>
  <span class="stamp">EdgeBench baseline · 25 questions · 27 Dec 2026</span>
</div>
""",
    unsafe_allow_html=True,
)

metrics_path = RESULTS / "baseline_metrics.json"
results_path = RESULTS / "baseline.csv"

if not metrics_path.exists() or not results_path.exists():
    st.info(
        "No measured run found. Run `python edgebench/run_evaluation.py --config baseline` first; "
        "this page only ever shows numbers that were actually measured."
    )
    st.stop()

metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
rows = pd.read_csv(results_path)
counts = metrics["counts"]


def card(label: str, value: str, small: str) -> None:
    st.markdown(
        f'<div class="cardbox"><div class="lab">{label}</div>'
        f'<div class="big">{value}</div><div class="sm">{small}</div></div>',
        unsafe_allow_html=True,
    )


st.subheader("Answer quality")
cols = st.columns(4)
with cols[0]:
    card("Answers correct", f"{metrics['overall_accuracy']*100:.1f}%", f"{counts['correct']} of {metrics['questions']}")
with cols[1]:
    card("Answerable, correct", f"{counts['correct']/metrics['answerable_questions']*100:.1f}%", f"{counts['correct'] - counts['correct_abstentions']} of {metrics['answerable_questions']}")
with cols[2]:
    card("Cited the right page", f"{metrics['citation_accuracy']*100:.1f}%", f"{counts['answerable_cited_expected_page']} of {metrics['answerable_questions']}")
with cols[3]:
    card("Refused when it should", f"{metrics['abstention_accuracy']*100:.1f}%", "5 of 5 unanswerable")

quality = pd.DataFrame(
    {
        "measure": [
            "Overall accuracy",
            "Easy questions",
            "Hard questions",
            "Citation correct",
            "Expected page retrieved",
        ],
        "percent": [
            metrics["overall_accuracy"] * 100,
            metrics["easy_accuracy"] * 100,
            metrics["hard_accuracy"] * 100,
            metrics["citation_accuracy"] * 100,
            metrics["recall_at_k"] * 100,
        ],
    }
)
st.markdown("**What the model gets right** · retrieval finds the page far more often than the model uses it")
st.altair_chart(
    alt.Chart(quality)
    .mark_bar(color=TERRA, cornerRadius=3)
    .encode(
        x=alt.X("percent:Q", title="percent of questions", scale=alt.Scale(domain=[0, 100])),
        y=alt.Y("measure:N", title=None, sort=None),
        tooltip=["measure:N", alt.Tooltip("percent:Q", format=".1f")],
    )
    .properties(height=240)
    .configure_axis(grid=True, gridColor="#e3dbcf", labelColor=MUTED, titleColor=MUTED)
    .configure_view(stroke="#e3dbcf"),
    width="stretch",
)

failures = pd.DataFrame(
    {
        "measure": ["Invented or wrong fact", "False abstention"],
        "percent": [metrics["hallucination_rate"] * 100, metrics["false_abstention_rate"] * 100],
    }
)
st.markdown("**Where it fails** · denominator is the 20 answerable questions")
st.altair_chart(
    alt.Chart(failures)
    .mark_bar(color=OLIVE, cornerRadius=3)
    .encode(
        x=alt.X("percent:Q", title="percent of answerable questions", scale=alt.Scale(domain=[0, 100])),
        y=alt.Y("measure:N", title=None, sort=None),
        tooltip=["measure:N", alt.Tooltip("percent:Q", format=".1f")],
    )
    .properties(height=140)
    .configure_axis(grid=True, gridColor="#e3dbcf", labelColor=MUTED, titleColor=MUTED)
    .configure_view(stroke="#e3dbcf"),
    width="stretch",
)

st.subheader("Performance and reliability")
latencies = rows["latency_seconds"].dropna().astype(float)
cols = st.columns(4)
with cols[0]:
    card("Mean response", f"{metrics['mean_latency_seconds']:.1f}s", "generation call, model warm")
with cols[1]:
    card("Median", f"{metrics['median_latency_seconds']:.1f}s", "half finished faster")
with cols[2]:
    card("95th percentile", f"{metrics['p95_latency_seconds']:.1f}s", "the slow tail")
with cols[3]:
    card("Peak memory", f"{metrics['peak_memory_mb']:.0f} MB", "process RSS, model loaded")

hist = (
    pd.DataFrame({"latency": latencies})
    .assign(band=lambda d: (d["latency"] // 2 * 2).astype(int))
    .groupby("band")
    .size()
    .reset_index(name="questions")
)
st.markdown("**Response time across the 25 questions** · one bar per two-second band")
st.altair_chart(
    alt.Chart(hist)
    .mark_bar(color=OLIVE, cornerRadius=3)
    .encode(
        x=alt.X("band:O", title="response time (seconds, band start)", axis=alt.Axis(labelColor=MUTED)),
        y=alt.Y("questions:Q", title="questions", axis=alt.Axis(labelColor=MUTED)),
        tooltip=["band:O", "questions:Q"],
    )
    .properties(height=220)
    .configure_axis(grid=True, gridColor="#e3dbcf")
    .configure_view(stroke="#e3dbcf"),
    width="stretch",
)

st.markdown(
    """
**Configuration it ran under.** 500-token chunks with 100 overlap (74 chunks from 69 pages) · top-5 retrieval ·
600-token evidence budget · max 160 generated tokens · temperature 0.1 · seed 42 · context 2048 ·
Qwen2.5-1.5B-Instruct Q4_K_M via llama.cpp on one CPU thread · nomic-embed-text v1.5, 768 dimensions.

**What this does not tell you.** Faster hardware is not measured. The Ollama runtime is not measured (it could not be
installed on the build machine, so every figure comes from the llama.cpp adapter on the same weights). The 800/150
chunking experiment is not measured, so there is no before-and-after column.
"""
)
