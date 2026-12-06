"""Shared fixtures. Everything runs offline: hash embeddings + scripted or
extractive providers, so tests need no Ollama and no API keys."""

from __future__ import annotations

from pathlib import Path

import pytest

from masha.chunk import chunk_pages
from masha.embeddings import HashEmbedder
from masha.extract import extract_directory
from masha.llm import LLMResult, Provider, ProviderError
from masha.store import VectorStore

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DOCS = ROOT / "data" / "documents"


@pytest.fixture
def store(tmp_path) -> VectorStore:
    vs = VectorStore(tmp_path / "chroma", "test", HashEmbedder())
    vs.rebuild(chunk_pages(extract_directory(SAMPLE_DOCS), 800, 150))
    return vs


class ScriptedProvider(Provider):
    """Returns a fixed reply (or raises) - lets tests drive every branch.
    ``reply`` may be a function of the retrieved hits."""

    def __init__(self, name: str, reply=None, fail: bool = False):
        self.name, self.reply, self.fail = name, reply, fail
        self.calls = 0

    def answer(self, question, hits):
        self.calls += 1
        if self.fail:
            raise ProviderError(f"{self.name}: simulated outage")
        reply = self.reply(hits) if callable(self.reply) else self.reply
        return LLMResult(reply or "", self.name, 0.01)


def quoting(claim: str, source: int = 1, words: int = 8):
    """A reply that cites [S<source>] with a real quote of its first words."""

    def reply(hits):
        quote = " ".join(hits[source - 1].chunk.text.split()[:words])
        return f'{claim} [S{source}] "{quote}"'

    return reply


@pytest.fixture
def scripted():
    return ScriptedProvider
