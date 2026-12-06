"""Split pages into overlapping chunks. A chunk never crosses a page
boundary, so every chunk can be cited as "document, page N"."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from masha.extract import Page


@dataclass(frozen=True)
class Chunk:
    id: str
    document: str
    page: int
    text: str


def chunk_pages(pages: list[Page], size: int = 800, overlap: int = 150) -> list[Chunk]:
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be at least 0 and smaller than size")

    chunks: list[Chunk] = []
    for page in pages:
        for index, text in enumerate(_split(page.text, size, overlap)):
            digest = hashlib.sha1(f"{page.document}|{page.page}|{index}|{text}".encode()).hexdigest()[:16]
            chunks.append(Chunk(digest, page.document, page.page, text))
    return chunks


def _split(text: str, size: int, overlap: int) -> list[str]:
    text = " ".join(text.split())
    if len(text) <= size:
        return [text] if text else []
    parts = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # Prefer to cut at a sentence end, then at a space.
            cut = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
            if cut > start + size // 2:
                end = cut + 1
        parts.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [p for p in parts if p]
