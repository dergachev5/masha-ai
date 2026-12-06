Command line
============

``masha ingest``
   Extract, chunk, embed and index everything in ``MASHA_DOCUMENTS_DIR``.
   Replaces the existing index. Prints document, page and chunk counts.

``masha ask "QUESTION" [--json]``
   Ask one question. Prints the answer with citations and which model
   answered, or the reason Masha abstained. ``--json`` prints the full result,
   including every model attempt and the top retrieval score.

``masha eval``
   Run ``MASHA_EVAL_FILE`` once for every model in ``EVAL_PROVIDERS`` (or for
   ``LLM_PROVIDER`` + ``LLM_FALLBACK`` when it is empty), store each run in
   ``MASHA_RESULTS_DB`` and print the metrics. Exits with code 1 if any model's
   accuracy dropped more than ``MAX_ACCURACY_DROP`` since its previous run on
   an evaluation set of the same size.

``masha report [-n N]``
   Print the last ``N`` runs (default 5) of every provider in
   ``MASHA_RESULTS_DB``: accuracy, correct and false abstention, fallback rate,
   average latency, average input and output tokens and citation pass rate
   (see :doc:`/concepts/evaluation`).

   .. code-block:: text

      Started (UTC)     Provider                 Q  Accuracy  Correct abst.  False abst.  Fallback  Latency s  In tok  Out tok  Cit. pass
      ----------------  ----------------------  --  --------  -------------  -----------  --------  ---------  ------  -------  ---------
      2026-12-06 19:18  extractive              36       83%            70%           4%        0%       0.03       0        0       100%
      2026-12-06 19:18  ollama:qwen3-coder:30b  36       89%           100%          15%        0%       0.58     595       37        81%
      2026-12-06 19:18  ollama:qwen3:8b         36       97%           100%           4%        0%       2.76     597      213        93%

Python API
----------

The same steps are available from Python. This example runs offline and is
executed by the test suite on every commit:

.. literalinclude:: ../examples/ask_offline.py
   :language: python
