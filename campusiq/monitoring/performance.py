"""Latency and memory measurement.

Memory is read from the operating system for this process, because the model
runs inside it (llama.cpp) or inside a local service (Ollama). For Ollama runs we
report the client's own RSS and say so; it is not the model's footprint.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass

import psutil


def current_rss_mb() -> float:
    try:
        return psutil.Process().memory_info().rss / (1024 * 1024)
    except psutil.Error:
        return 0.0


def system_memory_mb() -> dict:
    try:
        vm = psutil.virtual_memory()
        return {
            "total_mb": round(vm.total / (1024 * 1024), 1),
            "available_mb": round(vm.available / (1024 * 1024), 1),
            "used_percent": vm.percent,
        }
    except psutil.Error:
        return {}


class MemoryTracker:
    """Tracks peak resident memory for one request."""

    def __init__(self) -> None:
        self.start_mb = current_rss_mb()
        self.peak_mb = self.start_mb

    def reset(self) -> None:
        self.start_mb = current_rss_mb()
        self.peak_mb = self.start_mb

    def sample(self) -> float:
        self.peak_mb = max(self.peak_mb, current_rss_mb())
        return self.peak_mb


@dataclass
class Timer:
    started: float = 0.0

    def __enter__(self) -> "Timer":
        self.started = time.perf_counter()
        return self

    def __exit__(self, *exc_info) -> None:
        self.elapsed = time.perf_counter() - self.started


@contextmanager
def timed() -> "TimedBlock":
    block = TimedBlock()
    block.elapsed = 0.0
    start = time.perf_counter()
    try:
        yield block
    finally:
        block.elapsed = time.perf_counter() - start


class TimedBlock:
    elapsed: float
