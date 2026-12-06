Switch or combine answering models
==================================

Masha uses two settings:

* ``LLM_PROVIDER`` — the primary model, always tried first.
* ``LLM_FALLBACK`` — a second model, called only when the primary fails or its
  answer doesn't pass citation checks.

Both accept ``ollama``, ``claude``, ``openai`` or ``extractive``.
``LLM_FALLBACK`` also accepts ``none``. Add ``:MODEL`` to pick a model other
than ``OLLAMA_MODEL``, ``CLAUDE_MODEL`` or ``OPENAI_MODEL``, for example
``LLM_PROVIDER=ollama:qwen3:8b``.

Local only (no cost)
--------------------

.. code-block:: bash

   LLM_PROVIDER=ollama
   LLM_FALLBACK=none

Local first, cloud when needed (recommended)
--------------------------------------------

.. code-block:: bash

   LLM_PROVIDER=ollama
   LLM_FALLBACK=claude
   ANTHROPIC_API_KEY=sk-ant-...

For OpenAI, set ``LLM_FALLBACK=openai`` and ``OPENAI_API_KEY`` instead.

If the API key is missing, the fallback is recorded as failed and Masha
abstains rather than returning an unverified answer.

Check which model answered
--------------------------

.. code-block:: bash

   masha ask "What is the maximum weight of a standard panel?" --json

The ``provider`` and ``fallback_used`` fields show who answered.
``attempts`` lists every model that was tried and why it was rejected:

.. list-table::
   :header-rows: 1

   * - Outcome
     - Meaning
   * - ``ok``
     - Answer accepted.
   * - ``error``
     - The model could not be reached (network, timeout, missing key).
   * - ``not_in_sources``
     - The model said the sources don't contain the answer.
   * - ``bad_citations``
     - The answer had no citations, cited sources that weren't provided, or a
       marker had no verbatim quote from its source.

Compare models
--------------

List the models in ``EVAL_PROVIDERS``. ``masha eval`` (and the evaluation Dag)
runs the whole evaluation set once per model, each alone without a fallback,
and records every run separately:

.. code-block:: bash

   EVAL_PROVIDERS=extractive,ollama:qwen3-coder:30b,ollama:qwen3:8b masha eval
   masha report

When ``EVAL_PROVIDERS`` is empty, ``masha eval`` evaluates ``LLM_PROVIDER`` with
``LLM_FALLBACK``: the same pair ``masha ask`` uses.

See :doc:`/concepts/evaluation` for how to read the results.

.. warning::

   Switching *answering* models is free. Switching *embeddings*
   (``EMBEDDINGS`` or ``EMBEDDING_MODEL``) is not: you must re-run
   ``masha ingest``. Masha refuses to search an index built with a different
   embedder.
