"""The decision flow: answer, escalate to fallback, or abstain."""

import re

import pytest

from masha import citations

from masha.answer import ABSTAINED, ANSWERED, Assistant
from masha.embeddings import HashEmbedder
from masha.llm import NOT_IN_SOURCES, ExtractiveProvider
from masha.store import EmbedderMismatch, VectorStore

from conftest import quoting

TORQUE = "What torque should the anchor bolts be tightened to?"


def test_local_answer_with_valid_citation(store, scripted):
    local = scripted("local", quoting("Tighten anchor bolts to 85 N·m."))
    cloud = scripted("cloud", quoting("unused"))
    answer = Assistant(store, local, cloud).ask(TORQUE)
    assert answer.status == ANSWERED
    assert answer.provider == "local" and not answer.fallback_used
    assert cloud.calls == 0
    assert "p. " in answer.text  # [S1] rendered as (document, p. N)


def test_bad_citation_escalates_to_cloud(store, scripted):
    local = scripted("local", "Tighten to 85 N·m.")  # no citation
    cloud = scripted("cloud", quoting("Tighten to 85 N·m."))
    answer = Assistant(store, local, cloud).ask(TORQUE)
    assert answer.status == ANSWERED
    assert answer.provider == "cloud" and answer.fallback_used
    assert answer.attempts[0].outcome == "bad_citations"


def test_citation_to_missing_source_is_rejected(store, scripted):
    local = scripted("local", "Tighten to 85 N·m. [S9]")
    answer = Assistant(store, local).ask(TORQUE)
    assert answer.status == ABSTAINED
    assert answer.reason == "no_verified_answer"


def test_local_outage_escalates_to_cloud(store, scripted):
    answer = Assistant(store, scripted("local", fail=True), scripted("cloud", quoting("85 N·m."))).ask(TORQUE)
    assert answer.status == ANSWERED and answer.fallback_used
    assert answer.attempts[0].outcome == "error"


def test_invented_quote_escalates_to_cloud(store, scripted):
    local = scripted("local", 'Tighten to 95 N·m. [S1] "Tighten anchor bolts to 95 N·m using any wrench"')
    cloud = scripted("cloud", quoting("Tighten to 85 N·m."))
    answer = Assistant(store, local, cloud).ask(TORQUE)
    assert answer.status == ANSWERED and answer.provider == "cloud"
    assert answer.attempts[0].outcome == "bad_citations"
    assert "not in the source" in answer.attempts[0].detail


def test_invented_quote_without_fallback_abstains(store, scripted):
    local = scripted("local", 'Tighten to 95 N·m. [S1] "Tighten anchor bolts to 95 N·m using any wrench"')
    answer = Assistant(store, local).ask(TORQUE)
    assert answer.status == ABSTAINED and answer.reason == "no_verified_answer"


def test_both_say_not_in_sources_means_abstain(store, scripted):
    answer = Assistant(store, scripted("local", NOT_IN_SOURCES), scripted("cloud", NOT_IN_SOURCES)).ask(TORQUE)
    assert answer.status == ABSTAINED and answer.reason == "not_in_sources"


def test_irrelevant_question_abstains_without_calling_models(store, scripted):
    local = scripted("local", quoting("anything"))
    answer = Assistant(store, local, min_relevance=0.35).ask("Who won the football match yesterday?")
    assert answer.status == ABSTAINED and answer.reason == "no_relevant_sources"
    assert local.calls == 0


def test_extractive_provider_answers_from_sources(store):
    answer = Assistant(store, ExtractiveProvider()).ask(TORQUE)
    assert answer.status == ANSWERED
    assert "85" in answer.text
    assert ("nw200-installation-guide.md", 3) in answer.sources
    assert answer.attempts[0].outcome == "ok"  # its quote passed validation


def test_extractive_provider_quotes_verbatim(store):
    hits = store.search(TORQUE, 4)
    reply = ExtractiveProvider().answer(TORQUE, hits).text
    assert re.search(r'\[S\d+\] "[^"]+"$', reply)
    assert citations.validate(reply, hits, store.pages()).valid


def test_changing_embedder_without_reindex_fails_loudly(store, tmp_path):
    other = VectorStore(tmp_path / "chroma", "test", HashEmbedder(dimensions=64))
    other.embedder.name = "something-else"
    with pytest.raises(EmbedderMismatch, match="Re-run the ingest"):
        other.search(TORQUE)
