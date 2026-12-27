"""EdgeBench metrics.

Every metric has an explicit denominator. Accuracy and citation accuracy are
reported separately: a correct answer with a wrong page is not a full success for
an institution that wants to verify the source.

Definitions
-----------
answerable_questions      questions whose answer exists in the document (easy + hard)
overall_accuracy          correct answers / 25
easy_accuracy             correct easy answers / 10
hard_accuracy             correct hard answers / 10
abstention_accuracy       correct abstentions on unanswerable questions / 5
citation_accuracy         answers citing the expected page / answerable questions
unsupported_answer_rate   answers that contain claims not supported by the document /
                          answerable questions  (graded by a human reader)
hallucination_rate        answers that state a document fact that is wrong or invented /
                          answerable questions
mean/median/p95_latency   seconds, generation call only (model already warm)
peak_memory_mb            peak resident memory of the process during the run
recall_at_k               expected page appears among the retrieved pages / answerable questions
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median


def _num(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _truthy(value) -> bool:
    return str(value).strip() in {"1", "1.0", "true", "True", "yes"}


def load_rows(results_path: Path, grades_path: Path | None) -> list[dict]:
    with results_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if grades_path and grades_path.exists():
        with grades_path.open(newline="", encoding="utf-8") as handle:
            grades = {row["question_id"]: row for row in csv.DictReader(handle)}
        for row in rows:
            grade = grades.get(row["question_id"])
            if grade:
                row["answer_correct"] = grade.get("answer_correct", row.get("answer_correct", ""))
                row["hallucination"] = grade.get("hallucination", row.get("hallucination", ""))
                row["notes"] = grade.get("notes", row.get("notes", ""))
    return rows


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    k = (len(ordered) - 1) * (pct / 100)
    low = int(k)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (k - low)


def compute(rows: list[dict]) -> dict:
    answerable = [r for r in rows if str(r.get("should_abstain", "0")).strip() in {"0", "", "false", "False"}]
    unanswerable = [r for r in rows if str(r.get("should_abstain", "0")).strip() in {"1", "true", "True"}]
    easy = [r for r in answerable if r.get("category", "").lower() == "easy"]
    hard = [r for r in answerable if r.get("category", "").lower() == "hard"]

    graded = [r for r in rows if r.get("answer_correct") not in (None, "")]
    latencies = [v for v in (_num(r.get("latency_seconds")) for r in rows) if v is not None]
    memories = [v for v in (_num(r.get("peak_memory_mb")) for r in rows) if v is not None]

    def correct(subset: list[dict]) -> int:
        return sum(1 for r in subset if _truthy(r.get("answer_correct")))

    def cite_ok(subset: list[dict]) -> int:
        return sum(1 for r in subset if _truthy(r.get("citation_correct")))

    def abstained(subset: list[dict]) -> int:
        return sum(1 for r in subset if _truthy(r.get("did_abstain")))

    def recall_ok(subset: list[dict]) -> int:
        hits = 0
        for row in subset:
            expected = _num(row.get("expected_page"))
            pages = [p for p in str(row.get("retrieved_pages", "")).split("|") if p]
            if expected is None:
                continue
            if str(int(expected)) in pages:
                hits += 1
        return hits

    metrics = {
        "questions": len(rows),
        "graded": len(graded),
        "answerable_questions": len(answerable),
        "unanswerable_questions": len(unanswerable),
        "overall_accuracy": round(correct(rows) / len(rows), 4) if rows else 0.0,
        "easy_accuracy": round(correct(easy) / len(easy), 4) if easy else 0.0,
        "hard_accuracy": round(correct(hard) / len(hard), 4) if hard else 0.0,
        "abstention_accuracy": round(abstained(unanswerable) / len(unanswerable), 4) if unanswerable else 0.0,
        "citation_accuracy": round(cite_ok(answerable) / len(answerable), 4) if answerable else 0.0,
        "unsupported_answer_rate": round(
            sum(1 for r in answerable if _truthy(r.get("hallucination"))) / len(answerable), 4
        ) if answerable else 0.0,
        "hallucination_rate": round(
            sum(1 for r in answerable if _truthy(r.get("hallucination"))) / len(answerable), 4
        ) if answerable else 0.0,
        "false_abstention_rate": round(abstained(answerable) / len(answerable), 4) if answerable else 0.0,
        "mean_latency_seconds": round(mean(latencies), 3) if latencies else 0.0,
        "median_latency_seconds": round(median(latencies), 3) if latencies else 0.0,
        "p95_latency_seconds": round(percentile(latencies, 95), 3) if latencies else 0.0,
        "peak_memory_mb": round(max(memories), 1) if memories else 0.0,
        "recall_at_k": round(recall_ok(answerable) / len(answerable), 4) if answerable else 0.0,
        "counts": {
            "correct": correct(rows),
            "correct_easy": correct(easy),
            "correct_hard": correct(hard),
            "correct_abstentions": abstained(unanswerable),
            "answerable_cited_expected_page": cite_ok(answerable),
            "recall_hits": recall_ok(answerable),
        },
    }
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute EdgeBench metrics")
    parser.add_argument("--results", required=True)
    parser.add_argument("--grades", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    rows = load_rows(Path(args.results), Path(args.grades) if args.grades else None)
    metrics = compute(rows)
    payload = json.dumps(metrics, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
