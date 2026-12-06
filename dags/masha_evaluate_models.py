"""Evaluate Masha's answering models.

Runs whenever the vector store asset is updated (after ingest). Every model in
``EVAL_PROVIDERS`` answers the evaluation set in its own mapped ``run_eval``
task (one at a time, so latencies are comparable), and each run is recorded in
SQLite. ``regression_gate`` fails if any model's accuracy dropped more than
``MAX_ACCURACY_DROP`` compared with its previous run on the same question set,
so a regression is visible in the Airflow UI.
"""

from __future__ import annotations

from datetime import datetime

from airflow.sdk import Asset, dag, task

VECTOR_STORE = Asset("masha://vector-store")


@dag(
    dag_id="masha_evaluate_models",
    schedule=[VECTOR_STORE],
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["masha", "evaluation"],
    doc_md=__doc__,
)
def masha_evaluate_models():
    @task
    def list_providers() -> list[str | None]:
        from masha.config import get_settings
        from masha.pipeline import eval_providers

        return eval_providers(get_settings())

    @task(max_active_tis_per_dagrun=1)
    def run_eval(provider: str | None) -> dict:
        from masha.config import get_settings
        from masha.pipeline import evaluate

        return evaluate(get_settings(), provider)

    @task
    def regression_gate(summaries: list[dict]) -> None:
        problems = [f"{s['primary_provider']}: {s['regression']}" for s in summaries if s["regression"]]
        if problems:
            raise ValueError("\n".join(problems))

    regression_gate(run_eval.expand(provider=list_providers()))


masha_evaluate_models()
