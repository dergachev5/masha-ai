"""ChromaDB wrapper. Embeddings are computed by masha and passed to Chroma
explicitly, so Chroma never downloads its own embedding model."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import chromadb

from masha.chunk import Chunk
from masha.embeddings import Embedder


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float  # cosine similarity, 1.0 = identical


class EmbedderMismatch(RuntimeError):
    pass


class VectorStore:
    def __init__(self, path: Path, collection: str, embedder: Embedder):
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(path))
        self._name = collection
        self.embedder = embedder

    def _collection(self, create: bool = True):
        if create:
            return self._client.get_or_create_collection(
                self._name,
                metadata={"hnsw:space": "cosine", "embedder": self.embedder.name},
            )
        return self._client.get_collection(self._name)

    def rebuild(self, chunks: list[Chunk], batch_size: int = 64) -> int:
        """Replace the whole collection. Full rebuilds keep the index
        consistent with the documents folder (deleted files disappear too)."""
        try:
            self._client.delete_collection(self._name)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
        collection = self._collection()
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start:start + batch_size]
            collection.add(
                ids=[c.id for c in batch],
                documents=[c.text for c in batch],
                embeddings=self.embedder.embed([c.text for c in batch]),
                metadatas=[{"document": c.document, "page": c.page} for c in batch],
            )
        return collection.count()

    def search(self, query: str, k: int = 4) -> list[Hit]:
        collection = self._collection(create=False)
        stored = (collection.metadata or {}).get("embedder")
        if stored and stored != self.embedder.name:
            raise EmbedderMismatch(
                f"The index was built with '{stored}' but the current embedder is "
                f"'{self.embedder.name}'. Re-run the ingest DAG or set EMBEDDINGS back."
            )
        if collection.count() == 0:
            return []
        result = collection.query(
            query_embeddings=self.embedder.embed([query]),
            n_results=min(k, collection.count()),
        )
        hits = []
        for cid, text, meta, distance in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            chunk = Chunk(cid, str(meta["document"]), int(meta["page"]), text)
            hits.append(Hit(chunk, 1.0 - float(distance)))
        return hits

    def pages(self) -> set[tuple[str, int]]:
        """All (document, page) pairs in the index - used to validate citations."""
        data = self._collection(create=False).get(include=["metadatas"])
        return {(str(m["document"]), int(m["page"])) for m in data["metadatas"]}
