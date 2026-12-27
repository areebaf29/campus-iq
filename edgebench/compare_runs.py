"""Build the before/after table from two metrics JSON files.

Usage:
  python edgebench/compare_runs.py --baseline experiments/results/baseline_metrics.json \
      --improved experiments/results/improved_metrics.json \
      --out experiments/results/comparison.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROWS = [
    ("Overall accuracy", "overall_accuracy", "pct", True),
    ("Easy accuracy", "easy_accuracy", "pct", True),
    ("Hard accuracy", "hard_accuracy", "pct", True),
    ("Correct abstention rate", "abstention_accuracy", "pct", True),
    ("Citation accuracy", "citation_accuracy", "pct", True),
    ("Unsupported answer rate", "unsupported_answer_rate", "pct", False),
    ("False abstention rate", "false_abstention_rate", "pct", False),
    ("Recall@5 (expected page retrieved)", "recall_at_k", "pct", True),
    ("Mean latency (s)", "mean_latency_seconds", "num", False),
    ("Median latency (s)", "median_latency_seconds", "num", False),
    ("P95 latency (s)", "p95_latency_seconds", "num", False),
    ("Peak memory (MB)", "peak_memory_mb", "num", False),
]


def fmt(value, kind: str) -> str:
    if value is None:
        return "n/a"
    if kind == "pct":
        return f"{value * 100:.1f}%"
    return f"{value:.2f}" if isinstance(value, float) and value < 100 else f"{value:.0f}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--improved", required=True)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    improved = json.loads(Path(args.improved).read_text(encoding="utf-8"))

    lines = [
        "| Metric | Baseline (500/100) | Experiment (800/150) | Difference | Verdict |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label, key, kind, higher_is_better in ROWS:
        b = base.get(key)
        i = improved.get(key)
        if b is None or i is None:
            continue
        diff = i - b
        if kind == "pct":
            diff_text = f"{diff * 100:+.1f} pp"
        else:
            diff_text = f"{diff:+.2f}"
        if abs(diff) < 1e-9:
            verdict = "unchanged"
        elif (diff > 0) == higher_is_better:
            verdict = "better"
        else:
            verdict = "worse"
        lines.append(f"| {label} | {fmt(b, kind)} | {fmt(i, kind)} | {diff_text} | {verdict} |")

    table = "\n".join(lines)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(table + "\n", encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
