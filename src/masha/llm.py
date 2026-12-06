"""Answering models behind one interface.

Every provider receives the question plus numbered sources and must answer
using citation markers like ``[S1]``, each followed by a verbatim quote from
that source (see masha.citations). If the sources do not contain the answer,
it must reply with exactly ``NOT_IN_SOURCES``.

Providers:

* ``ollama``     - local model (default: Qwen3 Coder) via the Ollama HTTP API.
* ``claude``     - Anthropic Messages API, needs ``ANTHROPIC_API_KEY``.
* ``openai``     - OpenAI Chat Completions API, needs ``OPENAI_API_KEY``.
* ``extractive`` - no model at all: returns the best-matching source sentence
  and quotes it.
  Deterministic, used by tests, CI and the offline quick start.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass

import httpx

from masha.citations import QUOTE_MAX_WORDS, QUOTE_MIN_WORDS
from masha.config import Settings
from masha.store import Hit

NOT_IN_SOURCES = "NOT_IN_SOURCES"

SYSTEM_PROMPT = f"""You answer questions about engineering documents.
Rules:
1. Use ONLY the numbered sources provided. Never use outside knowledge.
2. After every sentence that states a fact, add the marker of the source it came from, like [S1] or [S2],
   followed by a quote of 5 to 25 words copied exactly, word for word, from that source, in double quotes.
   Example: Tighten anchor bolts to 85 N·m. [S1] "Tighten anchor bolts to 85 N·m using a calibrated torque wrench"
3. If the sources do not contain the answer, reply with exactly: {NOT_IN_SOURCES}
4. Be short and precise. Keep numbers and units exactly as written in the source."""


class ProviderError(RuntimeError):
    """The provider could not produce an answer (network, auth, timeout...)."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    provider: str
    latency_s: float
    input_tokens: int = 0
    output_tokens: int = 0


def format_sources(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[S{i}] ({h.chunk.document}, page {h.chunk.page})\n{h.chunk.text}" for i, h in enumerate(hits, start=1)
    )


def build_user_prompt(question: str, hits: list[Hit]) -> str:
    return f"Sources:\n\n{format_sources(hits)}\n\nQuestion: {question}"


class Provider:
    name = "base"

    def answer(self, question: str, hits: list[Hit]) -> LLMResult:
        raise NotImplementedError


class OllamaProvider(Provider):
    def __init__(self, host: str, model: str, timeout: float):
        self.host, self.model, self.timeout = host.rstrip("/"), model, timeout
        self.name = f"ollama:{model}"

    def answer(self, question: str, hits: list[Hit]) -> LLMResult:
        start = time.perf_counter()
        try:
            r = httpx.post(
                f"{self.host}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "options": {"temperature": 0},
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": build_user_prompt(question, hits)},
                    ],
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"{self.name}: {exc}") from exc
        return LLMResult(
            _strip_thinking(data["message"]["content"]),
            self.name,
            time.perf_counter() - start,
            data.get("prompt_eval_count", 0),
            data.get("eval_count", 0),
        )


class ClaudeProvider(Provider):
    def __init__(self, model: str, timeout: float):
        self.model, self.timeout = model, timeout
        self.name = f"claude:{model}"

    def answer(self, question: str, hits: list[Hit]) -> LLMResult:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ProviderError("claude: ANTHROPIC_API_KEY is not set")
        start = time.perf_counter()
        try:
            r = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                json={
                    "model": self.model,
                    "max_tokens": 1024,
                    "system": SYSTEM_PROMPT,
                    "messages": [{"role": "user", "content": build_user_prompt(question, hits)}],
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"{self.name}: {exc}") from exc
        text = "".join(block.get("text", "") for block in data.get("content", []))
        usage = data.get("usage", {})
        return LLMResult(text.strip(), self.name, time.perf_counter() - start,
                         usage.get("input_tokens", 0), usage.get("output_tokens", 0))


class OpenAIProvider(Provider):
    def __init__(self, model: str, timeout: float):
        self.model, self.timeout = model, timeout
        self.name = f"openai:{model}"

    def answer(self, question: str, hits: list[Hit]) -> LLMResult:
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ProviderError("openai: OPENAI_API_KEY is not set")
        start = time.perf_counter()
        try:
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": build_user_prompt(question, hits)},
                    ],
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"{self.name}: {exc}") from exc
        usage = data.get("usage", {})
        return LLMResult(data["choices"][0]["message"]["content"].strip(), self.name,
                         time.perf_counter() - start,
                         usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))


_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "for", "what", "which", "how", "are", "with", "that", "this", "from", "does", "must", "should"}


class ExtractiveProvider(Provider):
    """Picks the source sentence that shares the most words with the question
    and quotes it: ``[S2] "sentence"``. A sentence longer than 25 words is
    written out, followed by a quote of its first 25 words."""

    name = "extractive"

    def answer(self, question: str, hits: list[Hit]) -> LLMResult:
        start = time.perf_counter()
        q_words = {w for w in _WORD.findall(question.lower()) if len(w) > 2 and w not in _STOP}
        best, best_score = None, 0
        for i, hit in enumerate(hits, start=1):
            for sentence in re.split(r"(?<=[.!?])\s+", hit.chunk.text):
                words = sentence.split()
                if len(words) < QUOTE_MIN_WORDS:
                    continue  # too short to quote
                score = len(q_words & set(_WORD.findall(sentence.lower())))
                if score > best_score:
                    quote = " ".join(words[:QUOTE_MAX_WORDS]).replace('"', "")
                    # A short sentence is its own quote; a long one is stated, then quoted.
                    claim = "" if len(words) <= QUOTE_MAX_WORDS else " ".join(words) + " "
                    best, best_score = f'{claim}[S{i}] "{quote}"', score
        text = best if best and best_score >= 2 else NOT_IN_SOURCES
        return LLMResult(text, self.name, time.perf_counter() - start)


def _strip_thinking(text: str) -> str:
    """Some local models (Qwen3) emit <think>...</think> before the answer."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def make_provider(name: str, settings: Settings) -> Provider | None:
    """Build a provider from ``ollama``, ``claude``, ``openai``, ``extractive``
    or ``none``. ``ollama:MODEL``, ``claude:MODEL`` and ``openai:MODEL`` pick a
    model other than the one in the settings."""
    name = name.strip()
    kind, _, model = name.partition(":")
    kind = kind.lower()
    if kind in {"", "none"} and not model:
        return None
    if kind == "ollama":
        return OllamaProvider(settings.ollama_host, model or settings.ollama_model, settings.request_timeout)
    if kind == "claude":
        return ClaudeProvider(model or settings.claude_model, settings.request_timeout)
    if kind == "openai":
        return OpenAIProvider(model or settings.openai_model, settings.request_timeout)
    if kind == "extractive" and not model:
        return ExtractiveProvider()
    raise ValueError(f"Unknown provider {name!r} (use ollama, claude, openai, extractive or none;"
                     " ollama:MODEL, claude:MODEL, openai:MODEL for a specific model)")
