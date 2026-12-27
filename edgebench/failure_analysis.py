"""Failure analysis: pull the worst observed failures out of a graded run.

Only rows that were actually graded as incorrect (or that hallucinated) are
reported. Nothing is pre-written.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def _truthy(value) -> bool:
    return str(value).strip() in {"1", "1.0", "true", "True", "yes"}


def load(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def severity(row: dict) -> int:
    score = 0
    if _truthy(row.get("hallucination")):
        score += 3
    if not _truthy(row.get("answer_correct")):
        score += 2
    if not _truthy(row.get("citation_correct")):
        score += 1
    if row.get("category", "").lower() == "hard":
        score += 1
    return score


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--grades", required=True)
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    rows = load(Path(args.results))
    grades = {row["question_id"]: row for row in load(Path(args.grades))}
    for row in rows:
        grade = grades.get(row["question_id"], {})
        row["answer_correct"] = grade.get("answer_correct", "")
        row["hallucination"] = grade.get("hallucination", "")
        row["notes"] = grade.get("notes", "")

    failures = [r for r in rows if not _truthy(r.get("answer_correct")) or _truthy(r.get("hallucination"))]
    failures.sort(key=severity, reverse=True)

    out_lines: list[str] = []
    for row in failures[: args.top]:
        out_lines.append(
            "\n".join(
                [
                    f"### {row['question_id']} ({row['category']})",
                    f"**Question:** {row['question']}",
                    f"**Expected:** {row.get('expected_answer', '')} (page {row.get('expected_page', 'n/a')})",
                    f"**Actual:** {row.get('actual_answer', '')}",
                    f"**Retrieved pages:** {row.get('retrieved_pages', '')}",
                    f"**Abstained:** {row.get('did_abstain', '')} ({row.get('abstain_reason', '')})",
                    f"**Grader note:** {row.get('notes', '')}",
                ]
            )
        )
    text = "\n\n".join(out_lines) if out_lines else "No graded failures found."
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
