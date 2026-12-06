"""Citation validation.

Every citation has two parts: a source marker and a verbatim quote from that
source, written right after the marker::

    Tighten anchor bolts to 85 N·m. [S1] "Tighten anchor bolts to 85 N·m using a calibrated torque wrench"

An answer is valid only if:

1. it cites at least one source;
2. it cites only source numbers that were actually provided;
3. it cites pages that really exist in the index;
4. every marker is followed by a quote of 5-25 words that appears word for
   word in the cited chunk (case and whitespace are normalized; nothing else).

The quote check catches answers that cite the right source number but invent
or paraphrase what it says. Checking that the quote *supports* the sentence
(semantic validation) is planned for version 2 - see
docs/concepts/abstention.rst.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from masha.store import Hit

QUOTE_MIN_WORDS = 5
QUOTE_MAX_WORDS = 25

_MARKER = re.compile(r"\[S(\d+)\]")
# A marker, optionally followed by a quote in straight or curly double quotes.
_CITATION = re.compile(r"\[S(\d+)\](?:[ \t]*[:\-–—]?[ \t]*[\"“”]([^\"“”\n]*)[\"“”])?")


@dataclass
class CitationCheck:
    valid: bool
    cited: list[tuple[str, int]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    """Lowercase and collapse all whitespace to single spaces."""
    return " ".join(text.lower().split())


def validate(answer: str, hits: list[Hit], known_pages: set[tuple[str, int]] | None = None) -> CitationCheck:
    matches = list(_CITATION.finditer(answer))
    if not matches:
        return CitationCheck(False, problems=["answer has no citations"])

    problems, cited = [], []
    for match in matches:
        n, quote = int(match.group(1)), match.group(2)
        if not 1 <= n <= len(hits):
            problems.append(f"[S{n}] does not match any provided source")
            continue
        chunk = hits[n - 1].chunk
        ref = (chunk.document, chunk.page)
        if known_pages is not None and ref not in known_pages:
            problems.append(f"[S{n}] points to {ref[0]} page {ref[1]}, which is not in the index")
            continue
        problem = _check_quote(n, quote, chunk.text)
        if problem:
            problems.append(problem)
            continue
        if ref not in cited:
            cited.append(ref)
    return CitationCheck(not problems and bool(cited), cited, problems)


def _check_quote(n: int, quote: str | None, source_text: str) -> str | None:
    if quote is None:
        return f"[S{n}] has no quote"
    words = len(quote.split())
    if not QUOTE_MIN_WORDS <= words <= QUOTE_MAX_WORDS:
        return f"[S{n}] quote has {words} words, needs {QUOTE_MIN_WORDS}-{QUOTE_MAX_WORDS}"
    if normalize(quote) not in normalize(source_text):
        return f"[S{n}] quote is not in the source: \"{quote}\""
    return None


def render(answer: str, hits: list[Hit]) -> str:
    """Replace [S1] markers with readable (document, p. N) references."""

    def repl(match: re.Match) -> str:
        n = int(match.group(1))
        if 1 <= n <= len(hits):
            return f"({hits[n - 1].chunk.document}, p. {hits[n - 1].chunk.page})"
        return match.group(0)

    return _MARKER.sub(repl, answer)
