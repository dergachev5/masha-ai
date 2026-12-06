Abstention: when Masha doesn't answer
=======================================

In engineering work a confident wrong answer (a wrong torque value, a wrong
tolerance) is worse than no answer. Masha is designed to say "the documents
don't contain this" instead of guessing.

The three outcomes
------------------

.. list-table::
   :header-rows: 1

   * - Situation
     - What Masha does
   * - The local model answers, and its citations validate.
     - Returns the local answer with citations. No cloud cost.
   * - The documents contain relevant text, but the local answer fails
       (error, ``NOT_IN_SOURCES``, or invalid citations).
     - Calls the fallback model, if configured. Returns its answer only if
       its citations validate.
   * - The documents don't contain relevant text.
     - Abstains immediately. No model is called.

How Masha tells the second and third cases apart
--------------------------------------------------

The decision is made **before** any model is called, from retrieval scores.
If no chunk reaches ``MIN_RELEVANCE`` similarity, the documents don't cover
the question and Masha abstains with reason ``no_relevant_sources``. This saves
the cost of a cloud call that could only produce a guess.

If relevant chunks exist but no model produced a validated answer, Masha
abstains with reason ``not_in_sources`` or ``no_verified_answer``.

Citation validation
-------------------

Every citation is a source marker followed by a verbatim quote from that
source:

.. code-block:: text

   Tighten anchor bolts to 85 N·m. [S1] "Tighten anchor bolts to 85 N·m using a calibrated torque wrench"

Version 1 accepts an answer only if it:

1. cites at least one source;
2. cites only source numbers that were provided to the model;
3. cites pages that exist in the index;
4. follows **every** ``[S#]`` marker with a quote of 5–25 words, in straight
   or curly double quotes, that appears word for word in the cited chunk.
   Case and whitespace (including line breaks) are normalized; nothing else
   is. A paraphrase, a changed number or a quote from a different source
   fails.

An answer that fails any check counts as ``bad_citations``: the fallback model
is tried if one is configured, otherwise Masha abstains. The quote check
catches the most common way a model cheats a citation check: citing a real
source number while inventing what the source says.

The quote proves the cited text exists, not that it supports the sentence.
Version 2 will also check that the cited text supports the sentence
(semantic validation), for example by asking a second model to verify each
claim against its source.

Measuring abstention
--------------------

About a quarter of the evaluation questions (10 of 36) are deliberately
unanswerable, and most of those are near-miss traps. The
evaluation reports two rates that pull in opposite directions:

* **correct abstention rate** — share of unanswerable questions where Masha
  abstained. Should be high.
* **false abstention rate** — share of answerable questions where Masha
  abstained. Should be low.

Raising ``MIN_RELEVANCE`` improves the first and worsens the second. Tune it
with the evaluation, not by feel.

Choosing ``MIN_RELEVANCE`` for nomic-embed-text
-----------------------------------------------

Measured on 2026-12-06 with the 36-question set (26 answerable, 10
unanswerable), ``EMBEDDINGS=ollama``, ``EMBEDDING_MODEL=nomic-embed-text``,
``TOP_K=4``, each model alone with no fallback.

Top retrieval scores: answerable questions 0.612–0.862, unanswerable
0.477–0.715. The ranges overlap, so no threshold separates them: the near-miss
traps look as relevant to the embedder as real questions do. The threshold
can only catch the clearly off-topic questions cheaply. The models and the
citation checks handle the rest.

What the threshold alone does (abstain before any model is called):

.. list-table::
   :header-rows: 1

   * - ``MIN_RELEVANCE``
     - Unanswerable caught by the threshold
     - Answerable wrongly blocked
     - Margin to the lowest answerable score
   * - 0.30
     - 0 of 10
     - 0 of 26
     - 0.31
   * - 0.40
     - 0 of 10
     - 0 of 26
     - 0.21
   * - **0.50**
     - **2 of 10**
     - **0 of 26**
     - **0.11**
   * - 0.60
     - 3 of 10
     - 0 of 26
     - 0.01

End to end (threshold, model and citation checks together), correct /
false abstention:

.. list-table::
   :header-rows: 1

   * - ``MIN_RELEVANCE``
     - extractive
     - qwen3-coder:30b
     - qwen3:8b
   * - 0.30
     - 60% / 4%
     - 100% / 15%
     - 100% / 4%
   * - 0.40
     - 60% / 4%
     - 100% / 15%
     - 100% / 4%
   * - **0.50**
     - **70% / 4%**
     - **100% / 15%**
     - **100% / 4%**
   * - 0.60
     - 70% / 4%
     - 100% / 12%
     - 100% / 12%

**Choice: 0.50.** It is the highest value that still leaves a clear margin
(0.11) below the weakest answerable question. It abstains on the two
off-topic questions (warranty, torque wrench calibration) without calling a
model, and it blocks no answerable question. 0.60 catches one more
unanswerable question, but with a 0.01 margin any rephrased real question
could fall below it. It also removes lower-ranked chunks from the model's
context, which made qwen3:8b worse (false abstention 4% → 12%).

At every threshold, all false abstentions of the language models came from
citation checks, not from the threshold: a quote longer than 25 words, a
marker without a quote, or (only at 0.60) a quote shortened with "...". The
checks stay strict. A stricter prompt about the quote format was tried at 0.50
and dropped: it fixed one of qwen3-coder:30b's four rejected answers but made
the model answer the ``sealant-max-temp`` trap, so accuracy stayed at 89% and
correct abstention fell from 100% to 90%.

Re-tune when you change the embedding model, ``TOP_K``, chunking, or the
documents.
