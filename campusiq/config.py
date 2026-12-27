"""Central configuration for CampusIQ (EDGEWISE).

Every knob that an experiment is allowed to touch lives here, so changing one
variable means editing one file. Environment variables override the defaults so
the same code runs on a laptop, a lab desktop or a server without edits.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
PROCESSED_DIR = DATA_DIR / "processed"
INDEXES_DIR = DATA_DIR / "indexes"
LOGS_DIR = DATA_DIR / "logs"


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings."""

    # --- models -----------------------------------------------------------
    model_tag: str = os.getenv("CAMPUSIQ_MODEL", "campusiq-model")
    base_model_tag: str = os.getenv("CAMPUSIQ_BASE_MODEL", "qwen2.5:1.5b")
    embed_model: str = os.getenv("CAMPUSIQ_EMBED_MODEL", "nomic-embed-text")
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

    # --- generation -------------------------------------------------------
    num_ctx: int = _int("CAMPUSIQ_NUM_CTX", 2048)
    max_tokens: int = _int("CAMPUSIQ_MAX_TOKENS", 256)
    temperature: float = _float("CAMPUSIQ_TEMPERATURE", 0.1)
    request_timeout: int = _int("CAMPUSIQ_TIMEOUT", 300)

    # --- retrieval --------------------------------------------------------
    top_k: int = _int("CAMPUSIQ_TOP_K", 5)
    chunk_size: int = _int("CAMPUSIQ_CHUNK_SIZE", 500)
    chunk_overlap: int = _int("CAMPUSIQ_CHUNK_OVERLAP", 100)
    evidence_token_budget: int = _int("CAMPUSIQ_EVIDENCE_TOKENS", 1200)

    # Heuristic evidence-sufficiency gate. Cosine similarity on normalised
    # embeddings. It is a retrieval score, not a calibrated confidence value.
    min_top_score: float = _float("CAMPUSIQ_MIN_TOP_SCORE", 0.0)

    # --- misc -------------------------------------------------------------
    min_pages_required: int = _int("CAMPUSIQ_MIN_PAGES", 40)
    embed_batch_size: int = _int("CAMPUSIQ_EMBED_BATCH", 16)


def get_settings(**overrides) -> Settings:
    """Return settings, optionally with explicit overrides (used by EdgeBench)."""
    base = Settings()
    if not overrides:
        return base
    return Settings(**{**base.__dict__, **overrides})


def ensure_dirs() -> None:
    for path in (DOCUMENTS_DIR, PROCESSED_DIR, INDEXES_DIR, LOGS_DIR):
        path.mkdir(parents=True, exist_ok=True)
