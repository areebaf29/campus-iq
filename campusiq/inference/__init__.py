"""Inference layer: platform-independent model interface and adapters."""
from .base_runtime import GenerationResult, ModelRuntime
from .llamacpp_runtime import LlamaCppRuntime, LlamaCppRuntimeError
from .ollama_runtime import OllamaRuntime, OllamaRuntimeError

__all__ = [
    "GenerationResult",
    "LlamaCppRuntime",
    "LlamaCppRuntimeError",
    "ModelRuntime",
    "OllamaRuntime",
    "OllamaRuntimeError",
]
