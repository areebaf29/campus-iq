"""Ollama adapter: the locked default runtime.

All HTTP to Ollama lives here. Time is measured around the HTTP call only, so
model load happens during warm-up and is not hidden inside a user's latency
number.
"""
from __future__ import annotations

import time

import requests

from .base_runtime import GenerationResult, ModelRuntime


class OllamaRuntimeError(Exception):
    """Raised when the local Ollama service cannot serve a request."""


class OllamaRuntime(ModelRuntime):
    name = "ollama"

    def __init__(
        self,
        model: str = "campusiq-model",
        host: str = "http://127.0.0.1:11434",
        num_ctx: int = 2048,
        max_tokens: int = 256,
        temperature: float = 0.1,
        timeout: int = 300,
    ) -> None:
        self.model = model
        self.host = host.rstrip("/")
        self.num_ctx = num_ctx
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout

    # ------------------------------------------------------------------ health
    def health_check(self) -> bool:
        try:
            response = requests.get(f"{self.host}/api/tags", timeout=5)
            if response.status_code != 200:
                return False
            names = {m.get("name", "") for m in response.json().get("models", [])}
            return any(n == self.model or n.split(":")[0] == self.model.split(":")[0] for n in names)
        except requests.RequestException:
            return False

    def warm_up(self) -> bool:
        """Load the model into memory so the first real question is not slower."""
        try:
            self.generate("Reply with the single word: ready", system="You are a test harness.")
            return True
        except OllamaRuntimeError:
            return False

    # ---------------------------------------------------------------- generate
    def generate(self, prompt: str, system: str | None = None) -> GenerationResult:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_ctx": self.num_ctx,
                "num_predict": self.max_tokens,
                "temperature": self.temperature,
                "top_p": 0.9,
                "seed": 42,
            },
        }
        started = time.perf_counter()
        try:
            response = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise OllamaRuntimeError(f"Ollama chat request failed: {exc}") from exc
        latency = time.perf_counter() - started

        data = response.json()
        text = (data.get("message") or {}).get("content", "").strip()
        if not text:
            raise OllamaRuntimeError("Ollama returned an empty answer")
        return GenerationResult(
            text=text,
            latency_seconds=latency,
            prompt_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
            raw=data,
        )
