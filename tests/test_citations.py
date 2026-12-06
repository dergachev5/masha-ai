"""Citation validation: markers, page checks and verbatim quotes."""

from masha.chunk import Chunk
from masha.citations import validate
from masha.store import Hit

TEXT = ("Tighten anchor bolts to 85 N·m using a calibrated torque wrench,\n"
        "and mark each bolt with paint after torquing.")
HITS = [Hit(Chunk("c1", "guide.md", 3, TEXT), 0.9), Hit(Chunk("c2", "spec.md", 1, "Short text only."), 0.5)]


def test_verbatim_quote_is_valid():
    check = validate('85 N·m. [S1] "Tighten anchor bolts to 85 N·m"', HITS, {("guide.md", 3)})
    assert check.valid and check.cited == [("guide.md", 3)]


def test_quote_normalizes_case_and_whitespace_across_line_breaks():
    answer = '85 N·m. [S1] "TORQUE WRENCH,   and mark each bolt"'
    assert validate(answer, HITS).valid


def test_curly_quotes_are_accepted():
    assert validate("85 N·m. [S1] “tighten anchor bolts to 85 N·m”", HITS).valid


def test_missing_quote_is_rejected():
    check = validate("Tighten to 85 N·m. [S1]", HITS)
    assert not check.valid and check.problems == ["[S1] has no quote"]


def test_paraphrased_quote_is_rejected():
    check = validate('85 N·m. [S1] "Anchor bolts are tightened to 85 N·m"', HITS)
    assert not check.valid and "not in the source" in check.problems[0]


def test_changed_number_in_quote_is_rejected():
    assert not validate('95 N·m. [S1] "Tighten anchor bolts to 95 N·m"', HITS).valid


def test_quote_from_another_source_is_rejected():
    assert not validate('85 N·m. [S2] "Tighten anchor bolts to 85 N·m"', HITS).valid


def test_quote_length_limits():
    assert not validate('85. [S1] "Tighten anchor bolts"', HITS).valid  # 3 words
    long_text = " ".join(f"w{i}" for i in range(30))
    hits = [Hit(Chunk("c", "d.md", 1, long_text), 0.9)]
    assert not validate(f'x [S1] "{long_text}"', hits).valid  # 30 words
    assert validate(f'x [S1] "{" ".join(long_text.split()[:25])}"', hits).valid  # 25 words


def test_every_marker_needs_its_own_quote():
    answer = '85 N·m. [S1] "Tighten anchor bolts to 85 N·m" Mark with paint. [S1]'
    check = validate(answer, HITS)
    assert not check.valid and check.problems == ["[S1] has no quote"]


def test_unknown_source_and_missing_page_still_rejected():
    assert not validate('x [S3] "Tighten anchor bolts to 85 N·m"', HITS).valid
    assert not validate('x [S1] "Tighten anchor bolts to 85 N·m"', HITS, known_pages={("other.md", 1)}).valid


def test_no_citation_is_rejected():
    assert validate("Tighten to 85 N·m.", HITS).problems == ["answer has no citations"]
