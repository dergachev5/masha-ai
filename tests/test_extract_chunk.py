import pytest

from masha.chunk import chunk_pages
from masha.extract import Page, extract_directory, extract_file


def test_page_markers_become_pages(tmp_path):
    doc = tmp_path / "manual.md"
    doc.write_text("Title\n<!-- page: 1 -->\nFirst.\n<!-- page: 2 -->\nSecond.\n", encoding="utf-8")
    pages = extract_file(doc)
    assert [(p.page, p.text) for p in pages] == [(1, "Title"), (1, "First."), (2, "Second.")]


def test_file_without_markers_is_page_one(tmp_path):
    doc = tmp_path / "note.txt"
    doc.write_text("Just one page.", encoding="utf-8")
    assert extract_file(doc) == [Page("note.txt", 1, "Just one page.")]


def test_unsupported_type_is_rejected(tmp_path):
    bad = tmp_path / "drawing.dwg"
    bad.write_bytes(b"\x00")
    with pytest.raises(ValueError, match="Unsupported"):
        extract_file(bad)


def test_missing_directory_has_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Documents directory"):
        extract_directory(tmp_path / "nope")


def test_chunks_never_cross_pages_and_respect_size():
    pages = [Page("a.md", 1, "word " * 400), Page("a.md", 2, "other " * 10)]
    chunks = chunk_pages(pages, size=200, overlap=50)
    assert all(len(c.text) <= 200 for c in chunks)
    assert {c.page for c in chunks} == {1, 2}
    assert len({c.id for c in chunks}) == len(chunks)


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_pages([], size=100, overlap=100)
