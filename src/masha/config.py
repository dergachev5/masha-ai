"""All settings come from environment variables, so the same code runs on a
laptop, in Docker, and in CI. See docs/reference/configuration.rst."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    documents_dir: Path = field(default_factory=lambda: Path(_env("MASHA_DOCUMENTS_DIR", "data/documents")))
    chroma_dir: Path = field(default_factory=lambda: Path(_env("MASHA_CHROMA_DIR", "data/chroma")))
    results_db: Path = field(default_factory=lambda: Path(_env("MASHA_RESULTS_DB", "data/eval_results.sqlite")))
    eval_file: Path = field(default_factory=lambda: Path(_env("MASHA_EVAL_FILE", "eval/questions.yaml")))
    collection: str = field(default_factory=lambda: _env("MASHA_COLLECTION", "engineering_docs"))

    # Embeddings must stay the same between ingest and query.
    # Changing this value means you must re-run the ingest DAG.
    embeddings: str = field(default_factory=lambda: _env("EMBEDDINGS", "ollama"))  # ollama | hash
    embedding_model: str = field(default_factory=lambda: _env("EMBEDDING_MODEL", "nomic-embed-text"))

    # Answering models: the primary is tried first, the fallback only if the
    # primary fails or its answer does not pass citation checks.
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "ollama"))  # ollama | claude | openai | extractive
    llm_fallback: str = field(default_factory=lambda: _env("LLM_FALLBACK", "none"))  # same values, or none
    ollama_host: str = field(default_factory=lambda: _env("OLLAMA_HOST", "http://localhost:11434"))
    ollama_model: str = field(default_factory=lambda: _env("OLLAMA_MODEL", "qwen3-coder:30b"))
    claude_model: str = field(default_factory=lambda: _env("CLAUDE_MODEL", "claude-sonnet-5-5"))
    openai_model: str = field(default_factory=lambda: _env("OPENAI_MODEL", "gpt-4.1-mini"))
    # Models compared by `masha eval` and the evaluation Dag, comma-separated,
    # each run alone (no fallback): extractive,ollama:qwen3-coder:30b,ollama:qwen3:8b
    # Empty: evaluate LLM_PROVIDER with LLM_FALLBACK, as `masha ask` answers.
    eval_providers: str = field(default_factory=lambda: _env("EVAL_PROVIDERS", ""))
    request_timeout: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT_SECONDS", "120")))

    chunk_size: int = field(default_factory=lambda: int(_env("CHUNK_SIZE", "800")))
    chunk_overlap: int = field(default_factory=lambda: int(_env("CHUNK_OVERLAP", "150")))
    top_k: int = field(default_factory=lambda: int(_env("TOP_K", "4")))
    # Below this similarity a chunk is treated as "not about the question".
    # If no chunk passes, the system abstains without calling any model.
    # Default depends on the embedder: hash scores sit on a lower scale.
    # 0.50 was chosen for nomic-embed-text, see docs/concepts/abstention.rst.
    min_relevance: float = field(
        default_factory=lambda: float(_env("MIN_RELEVANCE", "0.15" if _env("EMBEDDINGS", "ollama") == "hash" else "0.50"))
    )

    # Regression gate for the evaluation DAG and CI.
    max_accuracy_drop: float = field(default_factory=lambda: float(_env("MAX_ACCURACY_DROP", "0.05")))


def get_settings() -> Settings:
    return Settings()
