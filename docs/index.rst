MASHA AI — Multi-model Assistant for Search and Hybrid Automation
==================================================================

MASHA turns engineering documents (specifications, installation guides,
technical manuals) into an assistant named **Masha** that answers questions
with page-level citations, and says so when the documents don't contain the
answer.

Apache Airflow runs the pipeline: one Dag indexes the documents, a second Dag
evaluates the answering models every time the index changes and fails if
answer quality drops.

Masha answers with a local model first (Ollama) and calls a cloud model only
when the local answer can't be verified.

.. toctree::
   :maxdepth: 1
   :caption: Tutorials

   tutorials/getting-started

.. toctree::
   :maxdepth: 1
   :caption: How-to guides

   how-to/switch-provider
   how-to/add-documents
   how-to/troubleshooting

.. toctree::
   :maxdepth: 1
   :caption: Concepts

   concepts/architecture
   concepts/abstention
   concepts/evaluation

.. toctree::
   :maxdepth: 1
   :caption: Reference

   reference/configuration
   reference/cli
   reference/compatibility
