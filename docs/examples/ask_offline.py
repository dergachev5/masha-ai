"""Index the sample documents and ask Masha one question, fully offline."""

import tempfile
from pathlib import Path

from masha.answer import Assistant
from masha.chunk import chunk_pages
from masha.embeddings import HashEmbedder
from masha.extract import extract_directory
from masha.llm import ExtractiveProvider
from masha.store import VectorStore

DOCS = Path(__file__).resolve().parents[2] / "data" / "documents"

with tempfile.TemporaryDirectory() as tmp:
    store = VectorStore(Path(tmp), "example", HashEmbedder())
    store.rebuild(chunk_pages(extract_directory(DOCS)))

    masha = Assistant(store, primary=ExtractiveProvider())
    answer = masha.ask("How long does SX-50 sealant take to reach full cure?")

    print(answer.status)  # answered
    print(answer.text)    # ...full cure in 7 days... (nw200-sealant-specification.md, p. 3)
    assert answer.status == "answered" and "7 days" in answer.text
