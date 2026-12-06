Getting started
===============

In this tutorial you index two sample documents and ask Masha a question.
You start fully offline, with no models to download, then switch to a local
Ollama model.

You need Python 3.10 or later and Git.

1. Install
----------

.. code-block:: bash

   git clone https://github.com/dergachev5/masha-ai.git
   cd masha-ai
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"

2. Index the sample documents (offline)
---------------------------------------

The repository ships two fictional sample documents in ``data/documents/``.
``EMBEDDINGS=hash`` uses a simple built-in embedding, so nothing is downloaded.

.. code-block:: bash

   export EMBEDDINGS=hash
   masha ingest

You should see the number of documents, pages and chunks that were indexed:

.. code-block:: json

   {"documents": 2, "pages": 11, "chunks": 11, "embedder": "hash"}

3. Ask a question
-----------------

``LLM_PROVIDER=extractive`` answers with the best-matching sentence from the
documents, without any language model:

.. code-block:: bash

   export LLM_PROVIDER=extractive
   masha ask "What torque should the anchor bolts be tightened to?"

.. code-block:: text

   (nw200-installation-guide.md, p. 3) "Tighten anchor bolts to 85 N·m using a calibrated torque wrench, and mark each bolt with paint after torquing."

   -- answered by extractive

Every citation names the document and page and quotes the source word for
word. Masha checks that the quote really is in that page before it returns
the answer.

4. Ask something the documents don't cover
------------------------------------------

.. code-block:: bash

   masha ask "How many years is the manufacturer warranty on glass units?"

.. code-block:: text

   I can't give a reliable answer: the indexed documents do not contain this information.

   -- abstained: not_in_sources

Masha doesn't guess. See :doc:`/concepts/abstention`.

.. note::

   The offline ``extractive`` answerer only matches words, so it can be
   fooled. Ask "Which crane model is recommended for lifting the panels?" and
   it returns a sentence about lifting plans, which doesn't answer the
   question. A language model recognizes that the sources don't name a crane.
   The evaluation set includes this question to measure exactly this.

5. Switch to a local model
--------------------------

Install `Ollama <https://ollama.com>`_, then pull an embedding model and an
answering model:

.. code-block:: bash

   ollama pull nomic-embed-text
   ollama pull qwen3-coder:30b

Changing the embedding model changes how documents are stored, so re-index
after switching:

.. code-block:: bash

   export EMBEDDINGS=ollama LLM_PROVIDER=ollama
   masha ingest
   masha ask "What torque should the anchor bolts be tightened to?"

Next steps
----------

* Run the full pipeline in Airflow: :doc:`/concepts/architecture`
  explains the Dags, and the README has the ``docker compose`` commands.
* Add a cloud fallback model: :doc:`/how-to/switch-provider`.
* Measure answer quality: :doc:`/concepts/evaluation`.
