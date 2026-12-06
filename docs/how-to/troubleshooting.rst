Troubleshooting
===============

``EmbedderMismatch: The index was built with ...``
--------------------------------------------------

You changed ``EMBEDDINGS`` or ``EMBEDDING_MODEL`` after indexing. Vectors from
different embedding models can't be compared, so Masha stops instead of
returning wrong matches. Re-run ``masha ingest`` (or the ingest Dag), or switch
the setting back.

Every question is answered with ``abstained: no_relevant_sources``
------------------------------------------------------------------

No chunk reached the ``MIN_RELEVANCE`` similarity threshold. Check that:

* the documents were indexed (``masha ingest`` shows a chunk count above zero);
* ``MIN_RELEVANCE`` suits your embedder. Scores from ``hash`` and ``ollama``
  embeddings are on different scales. Use ``masha ask "..." --json`` and look
  at ``top_score`` for questions you know are covered, then set the threshold
  below those values.

``ollama:...: All connection attempts failed``
----------------------------------------------

Ollama is not running, or the container can't reach it.

* On the host: run ``ollama serve`` or open the Ollama app, then
  ``curl http://localhost:11434/api/tags``.
* In Docker Compose: ``OLLAMA_HOST`` must be
  ``http://host.docker.internal:11434``, not ``localhost``. Inside a container,
  ``localhost`` is the container itself.

The local model answers but ``bad_citations`` appears in ``attempts``
---------------------------------------------------------------------

The ``detail`` field says which check failed. Usually the model left out the
``[S1]`` marker or the quote after it, or "quoted" a paraphrase instead of the
exact source words (``quote is not in the source``). How often this happens
depends on the model, not simply its size: in the published run the larger
qwen3-coder:30b failed the check more often than qwen3:8b. The evaluation's
``citation_pass_rate`` measures it. Options: use a larger local model, set a
cloud ``LLM_FALLBACK``, or accept more abstentions. The evaluation's
``fallback_rate`` tells you how often this happens.

The evaluation Dag fails with ``Accuracy regression``
-----------------------------------------------------

Accuracy dropped more than ``MAX_ACCURACY_DROP`` compared with the previous
run of the same primary model on an evaluation set of the same size. This is
the gate working as intended. Compare
the two runs in the results database to find the questions that changed:

.. code-block:: bash

   sqlite3 data/eval_results.sqlite \
     "SELECT run_id, question_id, status, correct FROM results ORDER BY run_id, question_id;"

Dependency conflicts when building the Docker image
---------------------------------------------------

ChromaDB has many dependencies and can conflict with packages in the Airflow
image. If ``pip install`` fails during ``docker compose build``, check the
error for the conflicting package and pin a compatible ChromaDB version in
``pyproject.toml``.
