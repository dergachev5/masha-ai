Configuration
=============

All settings are environment variables. Copy ``.env.example`` to ``.env`` to
start.

Answering models
----------------

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Variable
     - Default
     - Description
   * - ``LLM_PROVIDER``
     - ``ollama``
     - Primary model: ``ollama``, ``claude``, ``openai``, ``extractive``.
       ``ollama:MODEL`` (likewise ``claude:``, ``openai:``) overrides the model.
   * - ``LLM_FALLBACK``
     - ``none``
     - Fallback model, same values plus ``none``.
   * - ``OLLAMA_HOST``
     - ``http://localhost:11434``
     - Ollama API address. In Docker Compose: ``http://host.docker.internal:11434``.
   * - ``OLLAMA_MODEL``
     - ``qwen3-coder:30b``
     - Local answering model.
   * - ``CLAUDE_MODEL``
     - ``claude-sonnet-5-5``
     - Anthropic model. Needs ``ANTHROPIC_API_KEY``.
   * - ``OPENAI_MODEL``
     - ``gpt-4.1-mini``
     - OpenAI model. Needs ``OPENAI_API_KEY``.
   * - ``EVAL_PROVIDERS``
     - empty
     - Models that ``masha eval`` and the evaluation Dag compare,
       comma-separated, each run alone without a fallback. Entries:
       ``extractive``, ``ollama``, ``claude``, ``openai``, optionally with
       ``:MODEL``, e.g. ``extractive,ollama:qwen3-coder:30b,ollama:qwen3:8b``.
       Empty: evaluate ``LLM_PROVIDER`` with ``LLM_FALLBACK``.
   * - ``LLM_TIMEOUT_SECONDS``
     - ``120``
     - Per-request timeout. A timeout counts as a failed attempt.

Embeddings
----------

Changing either variable requires re-running ``masha ingest``.

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Variable
     - Default
     - Description
   * - ``EMBEDDINGS``
     - ``ollama``
     - ``ollama`` for semantic embeddings, ``hash`` for offline keyword-level
       embeddings (tests, CI).
   * - ``EMBEDDING_MODEL``
     - ``nomic-embed-text``
     - Ollama embedding model.

Retrieval and quality
---------------------

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Variable
     - Default
     - Description
   * - ``CHUNK_SIZE``
     - ``800``
     - Maximum characters per chunk.
   * - ``CHUNK_OVERLAP``
     - ``150``
     - Characters repeated between neighboring chunks.
   * - ``TOP_K``
     - ``4``
     - Chunks retrieved per question.
   * - ``MIN_RELEVANCE``
     - ``0.50`` (``0.15`` with ``EMBEDDINGS=hash``)
     - Minimum cosine similarity for a chunk to count as relevant. Tune it
       with ``masha eval``; see :doc:`/concepts/abstention`.
   * - ``MAX_ACCURACY_DROP``
     - ``0.05``
     - Allowed accuracy drop between evaluation runs before the gate fails.

Paths
-----

.. list-table::
   :header-rows: 1
   :widths: 25 30 45

   * - Variable
     - Default
     - Description
   * - ``MASHA_DOCUMENTS_DIR``
     - ``data/documents``
     - Documents to index.
   * - ``MASHA_CHROMA_DIR``
     - ``data/chroma``
     - ChromaDB storage.
   * - ``MASHA_RESULTS_DB``
     - ``data/eval_results.sqlite``
     - Evaluation results.
   * - ``MASHA_EVAL_FILE``
     - ``eval/questions.yaml``
     - Evaluation questions.
   * - ``MASHA_COLLECTION``
     - ``engineering_docs``
     - ChromaDB collection name.
