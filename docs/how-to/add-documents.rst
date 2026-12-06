Add your own documents
======================

1. Put files in ``data/documents/``. Supported formats are PDF, Markdown and
   plain text. Subfolders are included.
2. Run ``masha ingest``, or trigger the ``masha_ingest_documents`` Dag in
   Airflow. The index is rebuilt from scratch, so deleted files disappear
   from the index too.
3. Add questions about the new documents to ``eval/questions.yaml``, including
   at least one question the documents *don't* answer.

Page numbers
------------

PDF pages are detected automatically. For Markdown and text files, mark pages
with a comment line so citations point to the right page:

.. code-block:: markdown

   <!-- page: 4 -->
   ## 4. Panel installation

A file without markers is treated as a single page 1.

.. note::

   Scanned PDFs without a text layer produce no text. Run OCR on them first.

Don't index confidential files in a public repository. The sample documents
are fictional for this reason.
