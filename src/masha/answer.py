"""Answer a question with citations, escalate when needed, abstain when the
documents do not support an answer.

Decision flow (see docs/concepts/abstention.rst):

1. Retrieve the top chunks. If none reaches ``MIN_RELEVANCE`` the documents do
   not cover the question: abstain at once, no model is called (no cost).
2. Ask the primary (local) model.
3. If it fails, says ``NOT_IN_SOURCES``, or its citations do not validate,
   ask the fallback (cloud) model, if one is configured.
4. If no model produced a validated answer: abstain.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from masha import citations
from masha.llm import NOT_IN_SOURCES, Provider, ProviderError
from masha.store import Hit, VectorStore

ANSWERED = "answered"
ABSTAINED = "abstained"

ABSTAIN_MESSAGE = "I can't give a reliable answer: the indexed documents do not contain this information."


@dataclass
class Attempt:
    provider: str
    outcome: str  # ok | error | not_in_sources | bad_citations
    detail: str = ""
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class Answer:
    status: str
    text: str
    reason: str = ""
    provider: str | None = None
    fallback_used: bool = False
    sources: list[tuple[str, int]] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    top_score: float = 0.0
    latency_s: float = 0.0


class Assistant:
    def __init__(
        self,
        store: VectorStore,
        primary: Provider,
        fallback: Provider | None = None,
        top_k: int = 4,
        min_relevance: float = 0.35,
    ):
        self.store = store
        self.primary = primary
        self.fallback = fallback
        self.top_k = top_k
        self.min_relevance = min_relevance

    def ask(self, question: str) -> Answer:
        start = time.perf_counter()
        hits = self.store.search(question, self.top_k)
        top_score = max((h.score for h in hits), default=0.0)
        relevant = [h for h in hits if h.score >= self.min_relevance]

        if not relevant:
            return Answer(ABSTAINED, ABSTAIN_MESSAGE, reason="no_relevant_sources",
                          top_score=top_score, latency_s=time.perf_counter() - start)

        known_pages = self.store.pages()
        attempts: list[Attempt] = []
        providers = [p for p in (self.primary, self.fallback) if p is not None]

        for index, provider in enumerate(providers):
            attempt = self._try(provider, question, relevant, known_pages)
            attempts.append(attempt)
            if attempt.outcome == "ok":
                return Answer(
                    ANSWERED,
                    citations.render(attempt.detail, relevant),
                    provider=provider.name,
                    fallback_used=index > 0,
                    sources=citations.validate(attempt.detail, relevant).cited,
                    attempts=attempts,
                    top_score=top_score,
                    latency_s=time.perf_counter() - start,
                )

        last = attempts[-1].outcome
        reason = "not_in_sources" if last == "not_in_sources" else "no_verified_answer"
        return Answer(ABSTAINED, ABSTAIN_MESSAGE, reason=reason, fallback_used=len(attempts) > 1,
                      attempts=attempts, top_score=top_score, latency_s=time.perf_counter() - start)

    @staticmethod
    def _try(provider: Provider, question: str, hits: list[Hit], known_pages) -> Attempt:
        try:
            result = provider.answer(question, hits)
        except ProviderError as exc:
            return Attempt(provider.name, "error", str(exc))

        base = dict(provider=provider.name, latency_s=result.latency_s,
                    input_tokens=result.input_tokens, output_tokens=result.output_tokens)
        if result.text.strip().startswith(NOT_IN_SOURCES):
            return Attempt(outcome="not_in_sources", **base)
        check = citations.validate(result.text, hits, known_pages)
        if not check.valid:
            return Attempt(outcome="bad_citations", detail="; ".join(check.problems), **base)
        return Attempt(outcome="ok", detail=result.text, **base)
