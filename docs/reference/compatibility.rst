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
     - 3.10, 3.13, 3.14
     - CI runs 3.10 and 3.13; the Docker image uses 3.13; developed on 3.14.
       3.11 and 3.12 are not tested separately.
   * - Apache Airflow
     - 3.2.2
     - Dags use ``airflow.sdk`` and asset scheduling, so Airflow 2.x is not
       supported.
   * - ChromaDB
     - 1.5.9
     - ``pyproject.toml`` allows 0.5 or later.
   * - Ollama
     - 0.30.10
     - Needs ``/api/embed``, which replaced the older ``/api/embeddings`` endpoint.
   * - Local answering models
     - ``qwen3-coder:30b``, ``qwen3:8b``
     - Any Ollama chat model works, but models differ in how reliably they
       follow the citation format: measure it with ``citation_pass_rate``
       (see :doc:`/concepts/evaluation`).
   * - Embedding model
     - ``nomic-embed-text``
     -
