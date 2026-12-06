"""High-level steps shared by the Airflow DAGs and the command line."""

from __future__ import annotations

from masha.answer import Assistant
from masha.chunk import chunk_pages
from masha.config import Settings
from masha.embeddings import get_embedder
from masha.evaluate import check_regression, load_questions, previous_accuracy, run_evaluation
from masha.extract import extract_directory
from masha.llm import make_provider
from masha.store import VectorStore


def open_store(settings: Settings) -> VectorStore:
    return VectorStore(settings.chroma_dir, settings.collection, get_embedder(settings))


def ingest(settings: Settings) -> dict:
    pages = extract_directory(settings.documents_dir)
    if not pages:
        raise RuntimeError(f"No supported documents found in {settings.documents_dir}")
    chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
    count = open_store(settings).rebuild(chunks)
    return {
        "documents": len({p.document for p in pages}),
        "pages": len(pages),
        "chunks": count,
        "embedder": settings.embeddings,
    }


def build_assistant(settings: Settings, provider: str | None = None) -> Assistant:
    """The assistant ``masha ask`` uses (LLM_PROVIDER + LLM_FALLBACK), or, when
    ``provider`` is given, that single provider with no fallback."""
    primary = make_provider(provider or settings.llm_provider, settings)
    if primary is None:
        raise ValueError("The answering provider cannot be 'none'")
    fallback = None if provider else make_provider(settings.llm_fallback, settings)
    return Assistant(
        open_store(settings),
        primary,
        fallback,
        top_k=settings.top_k,
        min_relevance=settings.min_relevance,
    )


def eval_providers(settings: Settings) -> list[str | None]:
    """Providers to evaluate. ``None`` means the LLM_PROVIDER + LLM_FALLBACK pair."""
    names = [n.strip() for n in settings.eval_providers.split(",") if n.strip()]
    for name in names:  # fail before any run starts, not halfway through
        make_provider(name, settings)
    return names or [None]


def evaluate(settings: Settings, provider: str | None = None) -> dict:
    """Run the evaluation set for one provider, record it in SQLite and
    return the summary with ``previous_accuracy`` and ``regression`` added."""
    summary = run_evaluation(
        build_assistant(settings, provider),
        load_questions(settings.eval_file),
        settings.results_db,
        settings.embeddings,
    )
    previous = previous_accuracy(settings.results_db, summary["run_id"], summary["primary_provider"],
                                 summary["questions"])
    summary["previous_accuracy"] = previous
    summary["regression"] = check_regression(summary, previous, settings.max_accuracy_drop)
    return summary
