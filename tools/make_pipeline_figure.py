"""Draw docs/pipeline.png from the layer list the README uses.

    pip install matplotlib
    python tools/make_pipeline_figure.py

The diagram is hand-laid rather than generated from imports, so it is worth
checking against campusiq/pipeline.py when the order of the stages changes.
Colours: terracotta and sage on warm cream.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "pipeline.png"

CREAM = "#faf6ef"
INK = "#3b3630"
SOFT = "#7a7266"
TERRACOTTA = "#a8543c"
SAGE = "#7d8f6a"
BOX = "#f3ece1"
BOX_ANSWER = "#eef0e6"


def _box(ax, x, y, w, h, label, sub="", edge=TERRACOTTA, fill=BOX):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.4, edgecolor=edge, facecolor=fill))
    ax.text(x + w / 2, y + h / 2 + (0.06 if sub else 0), label, ha="center", va="center",
            fontsize=8.8, color=INK, weight="bold")
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.14, sub, ha="center", va="center",
                fontsize=7.0, color=SOFT)


def _arrow(ax, x1, y1, x2, y2, color=TERRACOTTA):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12,
                                 linewidth=1.2, color=color, shrinkA=0, shrinkB=0))


def main() -> Path:
    fig, ax = plt.subplots(figsize=(12.0, 5.0), facecolor=CREAM)
    ax.set_facecolor(CREAM)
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
        _box(ax, x, 1.75, w, h, label, sub, edge=SAGE)
    for i in range(6):
        _arrow(ax, xs[i] + w, 2.15, xs[i + 1], 2.15, color=SAGE)

    # the index is what retrieval searches: down from FAISS, across, then in
    mid_y = 3.15
    fx, tx = xs[6] + w / 2, xs[2] + w / 2
    ax.plot([fx, fx], [3.85, mid_y], color=TERRACOTTA, linewidth=1.2)
    ax.plot([fx, tx], [mid_y, mid_y], color=TERRACOTTA, linewidth=1.2)
    _arrow(ax, tx, mid_y, tx, 2.55)
    ax.text(tx + 0.15, mid_y + 0.08, "the question searches the index", fontsize=7.5, color=SOFT)

    _box(ax, xs[3], 0.55, 3 * w + 2 * gap, 0.72,
         "answer + [p.N] citations + latency + peak memory", "what the page shows",
         edge=SAGE, fill=BOX_ANSWER)
    _arrow(ax, xs[6] + w / 2, 1.75, xs[5] + w * 0.6, 1.27, color=SAGE)

    ax.text(0.25, 4.80, "Once per document", fontsize=9, color=SOFT, weight="bold")
    ax.text(0.25, 2.70, "Once per question", fontsize=9, color=SOFT, weight="bold")
    ax.text(0.25, 5.35, "CampusIQ: one machine, no cloud model, no document text leaving it",
            fontsize=12, color=INK, weight="bold")

    fig.tight_layout()
    fig.savefig(OUT, dpi=170, facecolor=CREAM)
    plt.close(fig)
    return OUT


if __name__ == "__main__":
    print(f"wrote {main().relative_to(ROOT)}")
