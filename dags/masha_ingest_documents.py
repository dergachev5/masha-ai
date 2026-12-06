"""Ingest engineering documents into Masha's vector store.

extract -> chunk -> embed -> index, as one rebuild task, then publish the
``masha://vector-store`` asset. Publishing the asset triggers the evaluation
Dag automatically, so every documentation change is followed by a quality check.
"""

from __future__ import annotations

from datetime import datetime

from airflow.sdk import Asset, dag, task

VECTOR_STORE = Asset("masha://vector-store")


@dag(
    dag_id="masha_ingest_documents",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["masha", "ingest"],
    doc_md=__doc__,
)
def masha_ingest_documents():
    @task
    def check_documents() -> int:
        from masha.config import get_settings
        from masha.extract import SUPPORTED

        settings = get_settings()
        files = [p for p in settings.documents_dir.rglob("*") if p.suffix.lower() in SUPPORTED]
        if not files:
            raise FileNotFoundError(f"No supported documents in {settings.documents_dir}")
        return len(files)

    @task(outlets=[VECTOR_STORE])
    def build_index(file_count: int) -> dict:
        from masha.config import get_settings
        from masha.pipeline import ingest

        stats = ingest(get_settings())
        stats["files_checked"] = file_count
        return stats

    build_index(check_documents())


masha_ingest_documents()
