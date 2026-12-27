"""Evaluation page: EdgeBench dashboards inside the product.

Views live in the native Streamlit sidebar as two tabs, Quality and Performance.
The page re-reads the results files on every render and refreshes itself on a
timer while it is open, so a run finishing in another terminal appears here
without a restart. It reads local files only; nothing is fetched from a network.

Palette: white, black and grey text, one restrained accent. No blue.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments" / "results"

INK, MUTED, LINE, ACCENT = "#111111", "#6b6b6b", "#e2e2e2", "#9c4a2f"
REFRESH_SECONDS = 30

st.set_page_config(page_title="CampusIQ · Evaluation", layout="wide")

st.markdown(
    f"""
<style>
  .block-container {{padding-top: 1.6rem; max-width: 1060px;}}
  .evalhead {{border-bottom:1px solid {LINE}; padding-bottom:.7rem; margin-bottom:.3rem; display:flex;
              align-items:baseline; gap:.7rem; flex-wrap:wrap;}}
  .evalhead .brand {{font-size:.7rem; letter-spacing:.18em; color:{MUTED}; font-weight:700;}}
  .evalhead .title {{font-family:Georgia,serif; font-size:1.55rem; color:{INK};}}
  .evalhead .stamp {{margin-left:auto; font-size:.76rem; color:{MUTED}; text-align:right;}}
  .cardbox {{background:#fff; border:1px solid {LINE}; border-radius:6px; padding:.95rem 1.05rem;}}
  .cardbox .lab {{font-size:.68rem; letter-spacing:.11em; text-transform:uppercase; color:{MUTED}; font-weight:700;}}
  .cardbox .big {{font-family:Georgia,serif; font-size:1.95rem; color:{INK}; line-height:1.15;}}
  .cardbox .sm {{font-size:.77rem; color:{MUTED};}}
</style>
""",
    unsafe_allow_html=True,
)


def read_json(name: str) -> dict | None:
    path = RESULTS / f"{name}_metrics.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(name: str) -> pd.DataFrame | None:
    path = RESULTS / f"{name}.csv"
    return pd.read_csv(path) if path.exists() else None


def newest_stamp(paths: list[Path]) -> str:
    existing = [p for p in paths if p.exists()]
    if not existing:
        return "no data yet"
    return datetime.fromtimestamp(max(p.stat().st_mtime for p in existing)).strftime("%d %b %Y, %H:%M:%S")


def card(label: str, value: str, small: str) -> None:
    st.markdown(
        f'<div class="cardbox"><div class="lab">{label}</div>'
        f'<div class="big">{value}</div><div class="sm">{small}</div></div>',
        unsafe_allow_html=True,
    )


def style(chart):
    return (
        chart.configure_axis(grid=True, gridColor=LINE, labelColor=MUTED, titleColor=MUTED)
        .configure_view(stroke=LINE)
        .configure_legend(labelColor=MUTED, titleColor=MUTED)
    )


view = st.sidebar.radio("Evaluation", ["Quality", "Performance"], label_visibility="collapsed")
st.sidebar.caption(f"Reads experiments/results/ and refreshes every {REFRESH_SECONDS}s.")
if st.sidebar.button("Refresh now", width="stretch"):
    st.rerun()


@st.fragment(run_every=REFRESH_SECONDS)
def dashboard() -> None:
    base = read_json("baseline")
    improved = read_json("improved")
    top2 = read_json("top2")
    rows = read_rows("baseline")
    watched = [RESULTS / f"{n}{s}" for n in ("baseline", "improved") for s in (".csv", "_metrics.json")]

    if base is None or rows is None:
        st.info(
            "No measured run found yet. Run `python edgebench/run_evaluation.py --config baseline` "
            "and this page will pick it up on its next refresh."
        )
        st.caption(f"Checked {datetime.now().strftime('%H:%M:%S')} · refresh {REFRESH_SECONDS}s")
        return

    st.markdown(
        f"""<div class="evalhead">
              <span class="brand">EDGEWISE · CAMPUSIQ</span>
              <span class="title">Evaluation · {view}</span>
              <span class="stamp">Data last written {newest_stamp(watched)}<br>
              Rendered {datetime.now().strftime('%d %b %Y, %H:%M:%S')} · auto refresh {REFRESH_SECONDS}s</span>
            </div>""",
        unsafe_allow_html=True,
    )
    st.caption(
        "Local files only. The page reflects the newest results in experiments/results/ each time it renders; "
        "it is not a live feed and does not fetch anything from the internet."
    )

    counts = base["counts"]
    answerable = base["answerable_questions"]
    answered_correct = counts["correct"] - counts["correct_abstentions"]

    if view == "Quality":
        cols = st.columns(4)
        with cols[0]:
            card("Answers correct", f"{base['overall_accuracy']*100:.1f}%", f"{counts['correct']} of {base['questions']}")
        with cols[1]:
            card("Answerable, correct", f"{answered_correct/answerable*100:.1f}%", f"{answered_correct} of {answerable}")
        with cols[2]:
            card("Cited the right page", f"{base['citation_accuracy']*100:.1f}%", f"{counts['answerable_cited_expected_page']} of {answerable}")
        with cols[3]:
            card("Refused when it should", f"{base['abstention_accuracy']*100:.1f}%", f"{counts['correct_abstentions']} of {base['unanswerable_questions']}")

        quality = pd.DataFrame(
            {
                "measure": ["Overall accuracy", "Easy questions", "Hard questions", "Citation correct", "Expected page retrieved"],
                "percent": [base["overall_accuracy"] * 100, base["easy_accuracy"] * 100, base["hard_accuracy"] * 100,
                            base["citation_accuracy"] * 100, base["recall_at_k"] * 100],
            }
        )
        st.markdown("**What the model gets right** · retrieval finds the page far more often than the model uses it")
        st.altair_chart(
            style(
                alt.Chart(quality).mark_bar(color=ACCENT, cornerRadius=2).encode(
                    x=alt.X("percent:Q", title="percent of questions", scale=alt.Scale(domain=[0, 100])),
                    y=alt.Y("measure:N", title=None, sort=None),
                    tooltip=["measure:N", alt.Tooltip("percent:Q", format=".1f")],
                ).properties(height=240)
            ),
            width="stretch",
        )

        failures = pd.DataFrame(
            {
                "measure": ["Invented or wrong fact", "False abstention"],
                "percent": [base["hallucination_rate"] * 100, base["false_abstention_rate"] * 100],
            }
        )
        st.markdown(f"**Where it fails** · denominator is the {answerable} answerable questions")
        st.altair_chart(
            style(
                alt.Chart(failures).mark_bar(color="#8a8a8a", cornerRadius=2).encode(
                    x=alt.X("percent:Q", title="percent of answerable questions", scale=alt.Scale(domain=[0, 100])),
                    y=alt.Y("measure:N", title=None, sort=None),
                    tooltip=["measure:N", alt.Tooltip("percent:Q", format=".1f")],
                ).properties(height=140)
            ),
            width="stretch",
        )

        experiment = top2 or improved
        if experiment is not None:
            labels = ("baseline top-5", "experiment top-2") if top2 else ("baseline 500/100", "experiment 800/150")
            st.markdown(f"**One setting changed · {labels[0]} against {labels[1]}**")
            pairs = pd.DataFrame(
                {
                    "metric": ["Overall accuracy", "Easy", "Hard", "Citation correct", "Page retrieved"],
                    labels[0]: [base["overall_accuracy"], base["easy_accuracy"], base["hard_accuracy"],
                                base["citation_accuracy"], base["recall_at_k"]],
                    labels[1]: [experiment["overall_accuracy"], experiment["easy_accuracy"], experiment["hard_accuracy"],
                                experiment["citation_accuracy"], experiment["recall_at_k"]],
                }
            ).melt(id_vars="metric", var_name="configuration", value_name="rate")
            pairs["percent"] = pairs["rate"] * 100
            st.caption(
                f"Baseline {base['questions']} questions, experiment {experiment['questions']} questions. Same model, prompt, "
                "embeddings and grading; only the one named setting differs."
            )
            st.altair_chart(
                style(
                    alt.Chart(pairs).mark_bar(cornerRadius=2).encode(
                        x=alt.X("metric:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
                        xOffset="configuration:N",
                        y=alt.Y("percent:Q", title="percent", scale=alt.Scale(domain=[0, 100])),
                        color=alt.Color("configuration:N",
                                        scale=alt.Scale(domain=[labels[0], labels[1]],
                                                        range=[ACCENT, "#b9b9b9"]),
                                        legend=alt.Legend(title=None, orient="top")),
                        tooltip=["metric:N", "configuration:N", alt.Tooltip("percent:Q", format=".1f")],
                    ).properties(height=260)
                ),
                width="stretch",
            )
        else:
            st.info("No second configuration is measured yet, so there is no before-and-after chart on this page.")

    else:
        latencies = rows["latency_seconds"].dropna().astype(float)
        cols = st.columns(4)
        with cols[0]:
            card("Mean response", f"{base['mean_latency_seconds']:.1f}s", "generation call, model warm")
        with cols[1]:
            card("Median", f"{base['median_latency_seconds']:.1f}s", "half finished faster")
        with cols[2]:
            card("95th percentile", f"{base['p95_latency_seconds']:.1f}s", "the slow tail")
        with cols[3]:
            card("Peak memory", f"{base['peak_memory_mb']:.0f} MB", "process RSS, model loaded")

        hist = (
            pd.DataFrame({"latency": latencies})
            .assign(band=lambda d: (d["latency"] // 2 * 2).astype(int))
            .groupby("band").size().reset_index(name="questions")
        )
        st.markdown(f"**Response time across the {base['questions']} questions** · one bar per two-second band")
        st.altair_chart(
            style(
                alt.Chart(hist).mark_bar(color=ACCENT, cornerRadius=2).encode(
                    x=alt.X("band:O", title="response time (seconds, band start)"),
                    y=alt.Y("questions:Q", title="questions"),
                    tooltip=["band:O", "questions:Q"],
                ).properties(height=220)
            ),
            width="stretch",
        )

        st.markdown(
            "**Configuration it ran under.** 500-token chunks with 100 overlap · top-5 retrieval · 600-token evidence budget · "
            "max 160 generated tokens · temperature 0.1 · context 2048 · Qwen2.5-1.5B-Instruct Q4_K_M via llama.cpp on one CPU thread · "
            "nomic-embed-text v1.5, 768 dimensions.\n\n"
            "**What this does not tell you.** Faster hardware is not measured. The Ollama runtime is not measured. "
            "Model load time is excluded from the latency figures."
        )


dashboard()
