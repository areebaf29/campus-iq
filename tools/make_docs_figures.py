"""Regenerate the two figures used in the README.

    python tools/make_docs_figures.py

Needs matplotlib, which is not in requirements.txt because only the docs use it:
    pip install matplotlib

The diagram is drawn from the same layer list the README table uses, and the
chart reads experiments/results/baseline_metrics.json, so neither figure can
show a number the evaluation did not produce.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
METRICS = ROOT / "experiments" / "results" / "baseline_metrics.json"

INK = "#1f2937"
SOFT = "#6b7280"
BOX = "#eef2ff"
EDGE = "#4f46e5"


def _box(ax, x, y, w, h, label, sub="", fill=BOX):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.4, edgecolor=EDGE, facecolor=fill))
    ax.text(x + w / 2, y + h / 2 + (0.06 if sub else 0), label, ha="center", va="center",
            fontsize=8.8, color=INK, weight="bold")
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.14, sub, ha="center", va="center",
                fontsize=7.0, color=SOFT)


def _arrow(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12,
                                 linewidth=1.2, color=EDGE, shrinkA=0, shrinkB=0))


def diagram() -> Path:
    """Two lanes: what runs once per document, and what runs per question."""
    fig, ax = plt.subplots(figsize=(12.0, 5.0))
    ax.set_xlim(0, 11.7)
    ax.set_ylim(0, 5.0)
    ax.axis("off")

    w, h, gap = 1.45, 0.80, 0.18
    xs = [0.25 + i * (w + gap) for i in range(7)]

    ingest = [
        ("PDF", "uploaded"),
        ("validate", "page count, size"),
        ("extract", "page by page"),
        ("clean", "whitespace, hyphens"),
        ("chunk", "page kept"),
        ("embed", "nomic-embed-text"),
        ("FAISS index", "on disk, CPU"),
    ]
    for x, (label, sub) in zip(xs, ingest):
        _box(ax, x, 3.85, w, h, label, sub)
    for i in range(6):
        _arrow(ax, xs[i] + w, 4.25, xs[i + 1], 4.25)

    ask = [
        ("question", "typed in the app"),
        ("embed query", "same model"),
        ("top-5", "retrieved passages"),
        ("prompt", "passages labelled"),
        ("Qwen2.5-1.5B", "local runtime"),
        ("citation check", "tags must exist"),
        ("abstention", "refuses when unsure"),
    ]
    for x, (label, sub) in zip(xs, ask):
        _box(ax, x, 1.75, w, h, label, sub)
    for i in range(6):
        _arrow(ax, xs[i] + w, 2.15, xs[i + 1], 2.15)

    # the index is what retrieval searches: down from FAISS, across, then in
    mid_y = 3.15
    fx, tx = xs[6] + w / 2, xs[2] + w / 2
    ax.plot([fx, fx], [3.85, mid_y], color=EDGE, linewidth=1.2)
    ax.plot([fx, tx], [mid_y, mid_y], color=EDGE, linewidth=1.2)
    _arrow(ax, tx, mid_y, tx, 2.55)
    ax.text(tx + 0.15, mid_y + 0.08, "the question searches the index", fontsize=7.5, color=SOFT)

    _box(ax, xs[3], 0.55, 3 * w + 2 * gap, 0.72,
         "answer + [p.N] citations + latency + peak memory", "what the page shows", fill="#f0fdf4")
    _arrow(ax, xs[6] + w / 2, 1.75, xs[5] + w * 0.6, 1.27)

    ax.text(0.25, 4.80, "Once per document", fontsize=9, color=SOFT, weight="bold")
    ax.text(0.25, 2.70, "Once per question", fontsize=9, color=SOFT, weight="bold")
    ax.text(0.25, 5.35, "CampusIQ: one machine, no cloud model, no document text leaving it",
            fontsize=12, color=INK, weight="bold")

    fig.tight_layout()
    out = DOCS / "pipeline.png"
    fig.savefig(out, dpi=170, facecolor="white")
    plt.close(fig)
    return out


def results_chart() -> Path:
    data = json.loads(METRICS.read_text())
    labels = [
        ("Easy\ncorrect\n(10)", data["easy_accuracy"]),
        ("Hard\ncorrect\n(10)", data["hard_accuracy"]),
        ("Wrong doc\nfact\n(20)", data["hallucination_rate"]),
        ("False\nabstention\n(20)", data["false_abstention_rate"]),
        ("Recall@5\n(20)", data["recall_at_k"]),
        ("Cited right\npage\n(20)", data["citation_accuracy"]),
        ("Refused\ncorrectly\n(5)", data["abstention_accuracy"]),
    ]
    names = [l for l, _ in labels]
    values = [v * 100 for _, v in labels]
    colors = ["#4f46e5", "#4f46e5", "#dc2626", "#dc2626", "#0ea5e9", "#dc2626", "#16a34a"]

    fig, ax = plt.subplots(figsize=(9.2, 4.2))
    bars = ax.bar(names, values, color=colors, edgecolor="white")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1.5, f"{value:.0f}%",
                ha="center", fontsize=9, color=INK, weight="bold")
    ax.set_ylim(0, 115)
    ax.set_ylabel("Percent of questions")
    ax.set_title("EdgeBench baseline: 25 questions, 500/100 chunks, llama.cpp on one CPU core",
                 fontsize=10.5, color=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", labelsize=8, colors=INK)
    ax.tick_params(axis="y", labelsize=8, colors=SOFT)
    fig.text(0.01, 0.01,
             "Read from experiments/results/baseline_metrics.json: "
             f"{data['counts']['correct']} of {data['questions']} answers correct overall. "
             "Red bars are the numbers to attack next.",
             fontsize=7.5, color=SOFT)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    out = DOCS / "baseline_results.png"
    fig.savefig(out, dpi=170, facecolor="white")
    plt.close(fig)
    return out


if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    for path in (diagram(), results_chart()):
        print(f"wrote {path.relative_to(ROOT)}")
