"""The one interface every inference runtime must satisfy.

Nothing above this layer knows whether the model is served by Ollama or loaded
from a GGUF file by llama.cpp, and nothing above it will need rewriting when an
Android runtime is added.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class GenerationResult:
    text: str
    latency_seconds: float
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    raw: dict = field(default_factory=dict)


class ModelRuntime(ABC):
    """Minimal contract: generate an answer, report health, name itself."""

    name: str = "base"

    @abstractmethod
    def generate(self, prompt: str, system: str | None = None) -> GenerationResult:
        raise NotImplementedError

    @abstractmethod
    def health_check(self) -> bool:
        raise NotImplementedError

    def describe(self) -> dict:
        return {"runtime": self.name, "healthy": self.health_check()}
