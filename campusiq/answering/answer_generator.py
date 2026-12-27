"""Answer generation: retrieve, prompt, generate, validate, decide."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..config import Settings
from ..inference.base_runtime import ModelRuntime
from ..monitoring.performance import MemoryTracker
from ..retrieval.retriever import Retrieved, Retriever
from .abstention import ABSTENTION_SENTENCE, AbstentionDecision, decide
from .citation_validator import CitationReport, validate_citations
from .prompt_builder import build_prompt


@dataclass
class AnswerResult:
    question: str
    answer: str
    raw_answer: str
    abstained: bool
    abstain_reason: str
    citations: CitationReport
    retrieved: list[Retrieved]
    latency_seconds: float
    total_seconds: float
    prompt_tokens: int | None
    output_tokens: int | None
    peak_memory_mb: float
    top_score: float
    runtime: str

    def evidence(self) -> list[dict]:
        return [
            {
                "rank": index,
                "page": item.chunk.page,
                "chunk_id": item.chunk.chunk_id,
                "score": round(item.score, 4),
                "text": item.chunk.text,
            }
            for index, item in enumerate(self.retrieved, start=1)
        ]

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "raw_answer": self.raw_answer,
            "abstained": self.abstained,
            "abstain_reason": self.abstain_reason,
            "cited_pages": self.citations.cited_pages,
            "valid_pages": self.citations.valid_pages,
            "invalid_pages": self.citations.invalid_pages,
            "has_valid_citation": self.citations.has_valid_citation,
            "retrieved_pages": [item.chunk.page for item in self.retrieved],
            "retrieved_chunk_ids": [item.chunk.chunk_id for item in self.retrieved],
            "top_score": round(self.top_score, 4),
            "latency_seconds": round(self.latency_seconds, 3),
            "total_seconds": round(self.total_seconds, 3),
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "peak_memory_mb": round(self.peak_memory_mb, 1),
            "runtime": self.runtime,
            "evidence": self.evidence(),
        }


class AnswerGenerator:
    """Ties retrieval, prompting, inference and validation together."""

    def __init__(
        self,
        retriever: Retriever,
        runtime: ModelRuntime,
        settings: Settings | None = None,
    ) -> None:
        self.retriever = retriever
        self.runtime = runtime
        self.settings = settings or Settings()
        self.memory = MemoryTracker()

    def answer(self, question: str) -> AnswerResult:
        question = (question or "").strip()
        if not question:
            raise ValueError("Question is empty")

        started = time.perf_counter()
        self.memory.reset()
        retrieved = self.retriever.retrieve(question)
        top_score = self.retriever.top_score(retrieved)

        system_prompt, user_prompt = build_prompt(
            question, retrieved, token_budget=self.settings.evidence_token_budget
        )
        generation = self.runtime.generate(user_prompt, system=system_prompt)
        self.memory.sample()

        citations = validate_citations(generation.text, retrieved)
        decision: AbstentionDecision = decide(
            generation.text,
            citations,
            top_score,
            self.settings.min_top_score,
        )

        final_answer = ABSTENTION_SENTENCE if decision.abstained and not decision.model_abstained else generation.text
        if decision.abstained and not decision.model_abstained:
            final_answer = ABSTENTION_SENTENCE

        total = time.perf_counter() - started
        return AnswerResult(
            question=question,
            answer=final_answer,
            raw_answer=generation.text,
            abstained=decision.abstained,
            abstain_reason=decision.reason,
            citations=citations,
            retrieved=retrieved,
            latency_seconds=generation.latency_seconds,
            total_seconds=total,
            prompt_tokens=generation.prompt_tokens,
            output_tokens=generation.output_tokens,
            peak_memory_mb=self.memory.peak_mb,
            top_score=top_score,
            runtime=self.runtime.name,
        )
