"""Read documents into (document, page, text) records.

Supported formats:

* ``.pdf`` - one record per PDF page.
* ``.md`` / ``.txt`` - a line ``<!-- page: N -->`` starts page N.
  Files without markers are a single page 1.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED = {".pdf", ".md", ".txt"}
_PAGE_MARKER = re.compile(r"^<!--\s*page:\s*(\d+)\s*-->\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Page:
    document: str
    page: int
    text: str


def extract_file(path: Path) -> list[Page]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix in {".md", ".txt"}:
        return _extract_text(path)
    raise ValueError(f"Unsupported file type: {path.name} (supported: {sorted(SUPPORTED)})")


def extract_directory(directory: Path) -> list[Page]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Documents directory not found: {directory}")
    pages: list[Page] = []
    for path in sorted(directory.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED:
            pages.extend(extract_file(path))
    return pages


def _extract_pdf(path: Path) -> list[Page]:
    from pypdf import PdfReader  # imported lazily: only needed for PDFs

    reader = PdfReader(str(path))
    pages = []
    for number, pdf_page in enumerate(reader.pages, start=1):
        text = (pdf_page.extract_text() or "").strip()
        if text:
            pages.append(Page(path.name, number, text))
    return pages


def _extract_text(path: Path) -> list[Page]:
    raw = path.read_text(encoding="utf-8")
    markers = list(_PAGE_MARKER.finditer(raw))
    if not markers:
        text = raw.strip()
        return [Page(path.name, 1, text)] if text else []

    pages = []
    preamble = raw[: markers[0].start()].strip()
    if preamble:
        pages.append(Page(path.name, 1, preamble))
    for i, marker in enumerate(markers):
        end = markers[i + 1].start() if i + 1 < len(markers) else len(raw)
        text = raw[marker.end():end].strip()
        if text:
            pages.append(Page(path.name, int(marker.group(1)), text))
    return pages
