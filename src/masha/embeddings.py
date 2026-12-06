"""Embedding backends.

* ``ollama`` - real semantic embeddings from a local Ollama model.
* ``hash``   - a deterministic bag-of-words hash. No model, no network.
  Used by tests, CI and the offline quick start. Good enough for keyword-level
  retrieval on small document sets, not for production.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

import httpx

from masha.config import Settings

_WORD = re.compile(r"[a-z0-9]+")
_STOP = set(
    "the and for are was were with that this from what which how when where who does must should can "
    "into onto than then them they their there these those been being have has had not but all any "
    "each per its our your you will shall may might also only use used using".split()
)


def _stem(word: str) -> str:
    """Very small suffix stripper so 'tightened' and 'tighten' match."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbedder:
    name = "hash"

    def __init__(self, dimensions: int = 512):
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for word in _WORD.findall(text.lower()):
            if len(word) < 2 or word in _STOP:
                continue
            word = _stem(word)
            bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimensions
            vector[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


class OllamaEmbedder:
    def __init__(self, host: str, model: str, timeout: float = 120):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(
            f"{self.host}/api/embed",
            json={"model": self.model, "input": texts},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["embeddings"]


def get_embedder(settings: Settings) -> Embedder:
    if settings.embeddings == "hash":
        return HashEmbedder()
    if settings.embeddings == "ollama":
        return OllamaEmbedder(settings.ollama_host, settings.embedding_model, settings.request_timeout)
    raise ValueError(f"Unknown EMBEDDINGS value: {settings.embeddings!r} (use 'ollama' or 'hash')")
