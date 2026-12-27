"""Abstention tests."""
from __future__ import annotations

from campusiq.answering.abstention import ABSTENTION_SENTENCE, decide, model_abstained
from campusiq.answering.citation_validator import CitationReport


def cited(pages=(12,)) -> CitationReport:
    return CitationReport(
        cited_pages=list(pages),
        valid_pages=list(pages),
        invalid_pages=[],
        cited_sources=[],
        has_citation=bool(pages),
        has_valid_citation=bool(pages),
    )


def uncited() -> CitationReport:
    return CitationReport()


def test_canonical_sentence_is_abstention():
    assert model_abstained(ABSTENTION_SENTENCE)


def test_paraphrased_refusal_is_abstention():
    assert model_abstained("The document does not contain information about hostel fees.")
    assert model_abstained("This is not mentioned in the document.")


def test_real_answer_is_not_abstention():
    assert not model_abstained("The total credit requirement is 163 [p.12].")


def test_empty_answer_counts_as_abstention():
    assert model_abstained("   ")


def test_answered_with_valid_citation_is_not_abstention():
    decision = decide("163 credits [p.12]", cited((12,)), top_score=0.7)
    assert not decision.abstained
    assert decision.reason == "answered_with_evidence"


def test_missing_citation_is_a_citation_failure_not_an_abstention():
    # The answer is returned; the citation failure is scored separately.
    decision = decide("163 credits", uncited(), top_score=0.7)
    assert not decision.abstained
    assert decision.no_valid_citation
    assert "no_valid_citation" in decision.reason


def test_low_score_gate_only_when_configured():
    assert not decide("163 credits [p.12]", cited((12,)), top_score=0.10, min_top_score=0.0).abstained
    assert decide("163 credits [p.12]", cited((12,)), top_score=0.10, min_top_score=0.5).abstained


def test_model_abstention_wins_even_with_citation():
    decision = decide(ABSTENTION_SENTENCE, cited((12,)), top_score=0.9)
    assert decision.abstained
    assert decision.model_abstained
