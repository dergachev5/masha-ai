Compatibility
=============

Versions tested together for this release. Other versions may work but are
not checked in CI.

.. list-table::
   :header-rows: 1

   * - Component
     - Tested version
     - Notes
   * - Python
     - 3.10 – 3.12
     - CI runs 3.10 and 3.12.
   * - Apache Airflow
     - 3.2.x
     - Dags use ``airflow.sdk`` and asset scheduling, so Airflow 2.x is not
       supported.
   * - ChromaDB
     - 0.5 or later
     -
   * - Ollama
     - Any version with ``/api/embed``
     - ``/api/embed`` replaced the older ``/api/embeddings`` endpoint.
   * - Local answering model
     - ``qwen3-coder:30b``
     - Any Ollama chat model works. Smaller models cite less reliably.
   * - Embedding model
     - ``nomic-embed-text``
     -
