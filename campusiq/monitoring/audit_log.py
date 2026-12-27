"""Local audit log.

One JSON object per line, appended to data/logs/audit.jsonl. Document text is
never written in full: only the question, the pages used, the timing and the
abstention reason, so an institution can audit use without keeping another copy
of a sensitive document.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..config import LOGS_DIR


def _log_path() -> Path:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    return LOGS_DIR / "audit.jsonl"


def log_answer(record: dict) -> Path:
    """Append one answer event and return the log path."""
    path = _log_path()
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **record,
    }
    entry.pop("evidence", None)  # keep the log small and free of document text
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def read_log(limit: int = 50) -> list[dict]:
    path = _log_path()
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").strip().splitlines()[-limit:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
