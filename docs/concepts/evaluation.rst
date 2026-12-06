Evaluation and regression testing
=================================

Masha's answer quality is measured, not assumed. The ``masha_evaluate_models``
Dag runs the questions in ``eval/questions.yaml`` after every ingest, once for
every model in ``EVAL_PROVIDERS``, and stores the results in SQLite.

The evaluation set
------------------

36 questions about the two sample documents: 26 answerable and 10
unanswerable. Eight of the unanswerable ones are near-miss traps
(``crane-model`` and seven added for v1): they use the
documents' own vocabulary but ask for a fact the documents don't state. For
example, the guide gives the anchor bolt *torque* but not the bolt
*diameter*, and the *minimum* sealant temperature but not a maximum. A system
that matches keywords answers these; a system that checks its sources
abstains.

Scoring
-------

* **Answerable question** — correct if Masha answered, the answer contains every
  ``expected_keywords`` entry, and ``expected_document`` is among the cited
  sources.
* **Unanswerable question** — correct only if Masha abstained.

Keyword scoring is strict and simple. It catches wrong numbers, which are the
most dangerous errors in engineering documents, but it can mark a correct
answer as wrong if the wording differs (for example "2" instead of "two").
Choose keywords that any correct answer must contain.

Metrics per run
---------------

.. list-table::
   :header-rows: 1

   * - Metric
     - Meaning
   * - ``accuracy``
     - Share of all questions scored correct.
   * - ``correct_abstention_rate``
     - Unanswerable questions where Masha abstained.
   * - ``false_abstention_rate``
     - Answerable questions where Masha abstained.
   * - ``fallback_rate``
     - Questions where the fallback model was called. A rising value means
       the local model is struggling, and cloud cost is rising.
   * - ``avg_latency_s``
     - Average seconds per question.
   * - ``avg_input_tokens``, ``avg_output_tokens``
     - Average tokens per question that reached a model, summed over all its
       attempts (primary and fallback). Questions stopped by
       ``MIN_RELEVANCE`` before any model call are left out. Output tokens
       include reasoning tokens for models that think before answering
       (Qwen3). ``0`` for ``extractive``.
   * - ``citation_pass_rate``
     - Of the questions where the first model returned an answer to check,
       the share whose citations (markers, pages and verbatim quotes) passed on
       that first attempt. ``NOT_IN_SOURCES`` replies and errors are left out:
       there was nothing to cite. A falling value means the model is drifting
       from the citation format, and fallback cost or abstentions will rise.

Results databases created before these three metrics existed are upgraded
automatically the next time ``masha eval`` or ``masha report`` opens them. The
new columns of old runs are filled in from the per-question results already
stored.

Regression gate
---------------

After each run, accuracy is compared with the previous run **of the same
primary model on an evaluation set with the same number of questions** (runs
on a different set are not comparable). If it dropped by more than ``MAX_ACCURACY_DROP`` (default 5
percentage points) for any model, the ``regression_gate`` task fails and the Dag run turns
red in Airflow.

Typical causes: a new model version, a changed prompt, a chunking change, or
new documents that conflict with old ones.

Compare models
--------------

.. code-block:: bash

   EVAL_PROVIDERS=extractive,ollama:qwen3-coder:30b,ollama:qwen3:8b masha eval

Each model answers alone, with no fallback, so the numbers describe that
model. In Airflow, ``run_eval`` is a mapped task with one instance per model.
The instances run one at a time, so latencies are not distorted by models
competing for the same machine.

Track results over time
-----------------------

``masha report`` shows the last runs of every provider:

.. code-block:: bash

   masha report --last 5

For anything else, query the database directly:

.. code-block:: bash

   sqlite3 -header -column data/eval_results.sqlite \
     "SELECT started_at, primary_provider, accuracy, fallback_rate
      FROM runs ORDER BY started_at;"
