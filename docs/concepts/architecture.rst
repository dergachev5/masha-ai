Architecture
============

.. code-block:: text

   data/documents/  (PDF, Markdown, text)
         │
         ▼
   ┌─────────────── Airflow: masha_ingest_documents (daily) ───────────────┐
   │  check_documents ──► build_index: extract → chunk → embed → ChromaDB │
   └──────────────────────────────┬───────────────────────────────────────┘
                                  │ updates Asset masha://vector-store
                                  ▼
   ┌─────────────── Airflow: masha_evaluate_models (on asset) ─────────────┐
   │  list_providers ──► run_eval (one per model) ──► regression_gate     │
   └──────────────────────────────────────────────────────────────────────┘

   Question ──► retrieve ──► local model ──► cited, validated answer
                   │              │ fails / bad citations
                   │              └──► cloud model ──► answer or abstain
                   └── nothing relevant ──► abstain (no model called)

Components
----------

.. list-table::
   :header-rows: 1

   * - Component
     - Role
   * - Apache Airflow 3
     - Schedules ingest and evaluation, retries failed tasks, shows history.
   * - ChromaDB
     - Stores chunk embeddings and finds the chunks closest to a question.
   * - Ollama
     - Runs the local embedding and answering models on the host machine.
   * - Claude / OpenAI APIs
     - Optional fallback when the local answer can't be verified.
   * - SQLite
     - Stores evaluation runs: accuracy, abstention, fallback rate, latency.
   * - Postgres
     - Airflow's own metadata database (Docker Compose only).

Design decisions
----------------

**Two Dags connected by an asset, not by a schedule.**
The evaluation Dag is scheduled on the ``masha://vector-store`` asset, so it
runs exactly when the index changes. A fixed schedule would either test a
stale index or waste runs when nothing changed.

**Full rebuild on every ingest.**
Rebuilding is simpler than tracking changed files and guarantees that
deleted documents leave the index. For a few thousand pages it takes
minutes. Incremental indexing is worth it only for much larger sets.

**Chunks never cross page boundaries.**
Every chunk belongs to exactly one page, so every citation can say
"document, page N". This costs a little retrieval quality on text that
continues across a page break.

**Embeddings are computed by MASHA, not by ChromaDB.**
The embedder's name is stored with the collection. A search with a different
embedder fails loudly instead of silently returning poor matches.

**SQLite for results, Postgres for Airflow.**
Airflow itself needs a real database for parallel tasks. Evaluation results
are small and append-only, and a single file is easy to inspect and back up.
