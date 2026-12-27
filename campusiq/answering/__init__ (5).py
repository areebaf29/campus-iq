"""Answering layer: prompts, generation, citations, abstention."""
from .abstention import ABSTENTION_SENTENCE, AbstentionDecision, decide, model_abstained
from .answer_generator import AnswerGenerator, AnswerResult
from .citation_validator import CitationReport, extract_cited_pages, validate_citations
from .prompt_builder import SYSTEM_PROMPT, build_prompt, build_user_prompt

__all__ = [
    "ABSTENTION_SENTENCE",
    "AbstentionDecision",
    "AnswerGenerator",
    "AnswerResult",
    "CitationReport",
    "SYSTEM_PROMPT",
    "build_prompt",
    "build_user_prompt",
    "decide",
    "extract_cited_pages",
    "model_abstained",
    "validate_citations",
]
