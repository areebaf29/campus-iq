"""llama.cpp adapter: same model file, no server, CPU only.

This exists for two honest reasons: it lets CampusIQ run where an Ollama
service cannot be installed, and it is the runtime used to produce the numbers
in this repository when Ollama was unavailable. It is not a claim that Ollama
works on this machine - docs/evaluation_report.md says which runtime produced
which number.
"""
from __future__ import annotations

import time
from pathlib import Path

from .base_runtime import GenerationResult, ModelRuntime


class LlamaCppRuntimeError(Exception):
    """Raised when the GGUF model cannot be loaded or sampled."""


class LlamaCppRuntime(ModelRuntime):
    name = "llamacpp"

    def __init__(
        self,
        model_path: str,
        num_ctx: int = 2048,
        max_tokens: int = 256,
        temperature: float = 0.1,
        n_threads: int = 2,
        seed: int = 42,
    ) -> None:
        if not Path(model_path).exists():
            raise LlamaCppRuntimeError(f"Model file not found: {model_path}")
        from llama_cpp import Llama  # lazy import: optional dependency

        self.model_path = model_path
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.seed = seed
        self._llm = Llama(
            model_path=model_path,
            n_ctx=num_ctx,
            n_threads=n_threads,
            n_batch=256,
            seed=seed,
            verbose=False,
        )
        self.metadata = dict(self._llm.metadata)

    def health_check(self) -> bool:
        try:
            self.generate("Say ready.", system="You are a health check.")
            return True
        except Exception:
            return False

    def warm_up(self) -> bool:
        return self.health_check()

    def generate(self, prompt: str, system: str | None = None) -> GenerationResult:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        started = time.perf_counter()
        try:
            out = self._llm.create_chat_completion(
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                top_p=0.9,
                seed=self.seed,
            )
        except Exception as exc:
            raise LlamaCppRuntimeError(f"llama.cpp generation failed: {exc}") from exc
        latency = time.perf_counter() - started
        text = (out["choices"][0]["message"].get("content") or "").strip()
        if not text:
            raise LlamaCppRuntimeError("Model returned an empty answer")
        usage = out.get("usage", {}) or {}
        return GenerationResult(
            text=text,
            latency_seconds=latency,
            prompt_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            raw={"usage": usage, "finish_reason": out["choices"][0].get("finish_reason")},
        )

    def describe(self) -> dict:
        quant = self.metadata.get("general.file_type")
        return {
            "runtime": self.name,
            "model": self.metadata.get("general.name"),
            "architecture": self.metadata.get("general.architecture"),
            "parameters": self.metadata.get("general.parameter_count"),
            "file_type_code": quant,
            "healthy": True,
        }
