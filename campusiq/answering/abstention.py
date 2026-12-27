"""Abstention: deciding that the document does not answer the question.

Two independent signals are combined, and both are reported:

1. The model itself emitted the abstention sentence (semantic, but the model can
   be overconfident).
2. A deterministic evidence check: no retrieved passage is cited, or the best
   retrieval score falls below a configurable floor.

The score floor is a retrieval heuristic, not a calibrated probability. It is
off by default (0.0) because the retrieval score distribution of one embedding
model does not transfer to another, and calling it a confidence score would be
dishonest. See docs/limitations.md.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .citation_validator import CitationReport

ABSTENTION_SENTENCE = (
    "I could not find sufficient evidence in the uploaded document to answer this question."
)

_ABSTENTION_MARKERS = [
    "could not find sufficient evidence",
    "cannot find sufficient evidence",
    "can't find sufficient evidence",
    "not enough evidence",
    "insufficient evidence",
    "does not contain",
    "doesn't contain",
    "do not contain",
    "no information about",
    "not mentioned in the document",
    "not provided in the document",
    "not specified in the document",
    "is not available in the document",
    "the document does not",
    "the provided document does not",
]

_NORMALISE = re.compile(r"[^a-z0-9 ]+")


@dataclass
class AbstentionDecision:
    abstained: bool
    reason: str
    model_abstained: bool
    no_valid_citation: bool
    low_retrieval_score: bool


def _normalise(text: str) -> str:
    return _NORMALISE.sub(" ", (text or "").lower()).strip()


def model_abstained(answer: str) -> bool:
    """True when the answer states that the document does not contain the answer."""
    normalised = _normalise(answer)
    if not normalised:
        return True
    if normalised.startswith("i could not find sufficient evidence"):
        return True
    return any(marker in normalised for marker in _ABSTENTION_MARKERS)


def decide(
    answer: str,
    citations: CitationReport,
    top_score: float,
    min_top_score: float = 0.0,
) -> AbstentionDecision:
    """Combine model abstention with the deterministic evidence checks."""
    model_says = model_abstained(answer)
    no_valid_citation = not citations.has_valid_citation
    low_score = min_top_score > 0.0 and top_score < min_top_score

    reasons: list[str] = []
    if model_says:
        reasons.append("model_abstained")
    if no_valid_citation:
        reasons.append("no_valid_citation")
    if low_score:
        reasons.append(f"low_retrieval_score({top_score:.3f}<{min_top_score:.3f})")

    # A missing citation is a citation failure, not an abstention. Turning it
    # into an abstention would hide the real behaviour the user cares about:
    # the answer is returned, and the citation is scored separately.
    abstained = model_says or low_score
    return AbstentionDecision(
        abstained=abstained,
        reason="+".join(reasons) if reasons else "answered_with_evidence",
        model_abstained=model_says,
        no_valid_citation=no_valid_citation,
        low_retrieval_score=low_score,
    )
