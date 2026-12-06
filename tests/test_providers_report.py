"""EVAL_PROVIDERS parsing, multi-provider evaluation and `masha report`."""

import json
import sqlite3

import pytest

from masha.cli import main
from masha.config import Settings
from masha.evaluate import SCHEMA, answer_stats, format_report, previous_accuracy, recent_runs
from masha.llm import ExtractiveProvider, OllamaProvider, make_provider
from masha.pipeline import eval_providers, ingest

from conftest import ROOT, SAMPLE_DOCS


def settings(**overrides) -> Settings:
    return Settings(**{"embeddings": "hash", "llm_provider": "extractive", "llm_fallback": "none", **overrides})


def test_provider_with_model_suffix():
    s = settings(ollama_model="default-model")
    assert make_provider("ollama:qwen3:8b", s).name == "ollama:qwen3:8b"
    assert make_provider("ollama", s).name == "ollama:default-model"
    assert isinstance(make_provider("ollama:qwen3-coder:30b", s), OllamaProvider)
    assert isinstance(make_provider(" Extractive ", s), ExtractiveProvider)
    assert make_provider("none", s) is None
    with pytest.raises(ValueError, match="Unknown provider"):
        make_provider("llama:7b", s)


def test_eval_providers_list_and_default():
    assert eval_providers(settings()) == [None]
    s = settings(eval_providers="extractive, ollama:qwen3-coder:30b,ollama:qwen3:8b,")
    assert eval_providers(s) == ["extractive", "ollama:qwen3-coder:30b", "ollama:qwen3:8b"]
    with pytest.raises(ValueError):
        eval_providers(settings(eval_providers="extractive,bogus"))


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    for key, value in {
        "EMBEDDINGS": "hash", "LLM_PROVIDER": "extractive", "LLM_FALLBACK": "none", "EVAL_PROVIDERS": "",
        "MASHA_DOCUMENTS_DIR": str(SAMPLE_DOCS), "MASHA_CHROMA_DIR": str(tmp_path / "chroma"),
        "MASHA_RESULTS_DB": str(tmp_path / "r.sqlite"), "MASHA_EVAL_FILE": str(ROOT / "eval" / "questions.yaml"),
    }.items():
        monkeypatch.setenv(key, value)
    ingest(Settings())
    return tmp_path


def test_cli_eval_runs_every_provider(workdir, monkeypatch, capsys):
    # Ollama is unreachable here: its run is recorded, every answer abstains
    # (provider error), and nothing crashes.
    monkeypatch.setenv("EVAL_PROVIDERS", "extractive,ollama:offline-model")
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "1")
    assert main(["eval"]) == 0
    with sqlite3.connect(workdir / "r.sqlite") as conn:
        providers = [r[0] for r in conn.execute("SELECT primary_provider FROM runs ORDER BY primary_provider")]
        reasons = {r[0] for r in conn.execute(
            "SELECT reason FROM results JOIN runs USING (run_id)"
            " WHERE primary_provider = 'ollama:offline-model' AND reason != 'no_relevant_sources'")}
    assert providers == ["extractive", "ollama:offline-model"]
    assert reasons == {"no_verified_answer"}

    assert main(["report", "--last", "3"]) == 0
    out = capsys.readouterr().out
    assert "Correct abst." in out and "extractive" in out and "ollama:offline-model" in out


def test_cli_eval_fails_on_regression(workdir, capsys):
    db = workdir / "r.sqlite"
    assert main(["eval"]) == 0
    with sqlite3.connect(db) as conn:  # pretend the previous run was perfect
        conn.execute("UPDATE runs SET accuracy = 1.0")
    assert main(["eval"]) == 1
    assert "Accuracy regression" in capsys.readouterr().err


def test_report_keeps_last_n_per_provider(workdir):
    db = workdir / "r.sqlite"
    for _ in range(3):
        assert main(["eval"]) == 0
    runs = recent_runs(db, last=2)
    assert len(runs) == 2 and {r["primary_provider"] for r in runs} == {"extractive"}
    assert runs[0]["started_at"] >= runs[1]["started_at"]
    table = format_report(runs).splitlines()
    assert len(table) == 4 and table[0].startswith("Started (UTC)")


def test_report_without_runs(tmp_path):
    assert recent_runs(tmp_path / "missing.sqlite") == []
    assert "No evaluation runs" in format_report([])


def test_previous_accuracy_ignores_other_question_sets(workdir):
    db = workdir / "r.sqlite"
    main(["eval"])
    main(["eval"])
    last = recent_runs(db, 1)[0]
    assert previous_accuracy(db, last["run_id"], "extractive", last["questions"]) is not None
    assert previous_accuracy(db, last["run_id"], "extractive", 13) is None


def attempt(outcome, tin=0, tout=0):
    return {"provider": "m", "outcome": outcome, "detail": "", "latency_s": 0.1,
            "input_tokens": tin, "output_tokens": tout}


def test_answer_stats_tokens_and_citation_pass_rate():
    stats = answer_stats([
        [],                                                        # threshold abstention: left out
        [attempt("ok", 500, 40)],                                  # passed first time
        [attempt("bad_citations", 600, 60), attempt("ok", 600, 50)],  # failed first, fallback fixed it
        [attempt("not_in_sources", 400, 4)],                       # nothing to cite: tokens yes, pass rate no
        [attempt("error")],
    ])
    assert stats["avg_input_tokens"] == (500 + 1200 + 400) / 4
    assert stats["avg_output_tokens"] == (40 + 110 + 4) / 4
    assert stats["citation_pass_rate"] == 0.5
    assert answer_stats([[], []]) == {"avg_input_tokens": None, "avg_output_tokens": None,
                                      "citation_pass_rate": None}


def test_summary_and_report_show_new_metrics(workdir, capsys):
    assert main(["eval"]) == 0
    out = capsys.readouterr().out
    summary = json.loads(out)
    assert summary["avg_input_tokens"] == 0  # extractive calls no LLM
    assert summary["citation_pass_rate"] == 1.0  # its quotes are verbatim by construction
    main(["report"])
    header = capsys.readouterr().out.splitlines()[0]
    assert "In tok" in header and "Out tok" in header and "Cit. pass" in header


OLD_RUNS = """CREATE TABLE runs (run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, primary_provider TEXT NOT NULL,
    fallback_provider TEXT, embedder TEXT NOT NULL, questions INTEGER NOT NULL, accuracy REAL NOT NULL,
    correct_abstention_rate REAL, false_abstention_rate REAL, fallback_rate REAL NOT NULL,
    avg_latency_s REAL NOT NULL)"""


def test_old_database_is_migrated_and_backfilled(workdir):
    db = workdir / "r.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute(OLD_RUNS)
        conn.execute("INSERT INTO runs VALUES ('old', '2026-01-01T00:00:00+00:00', 'ollama:m', NULL, 'ollama',"
                     " 2, 1.0, NULL, 0.0, 0.0, 0.5)")
        conn.executescript(SCHEMA)  # results table as before
        for qid, attempts in (("a", [attempt("ok", 300, 30)]), ("b", [attempt("bad_citations", 500, 50)])):
            conn.execute("INSERT INTO results (run_id, question_id, answerable, status, correct, fallback_used,"
                         " attempts) VALUES ('old', ?, 1, 'answered', 1, 0, ?)", (qid, json.dumps(attempts)))
    old = recent_runs(db)[0]  # reading migrates
    assert old["avg_input_tokens"] == 400 and old["avg_output_tokens"] == 40
    assert old["citation_pass_rate"] == 0.5
    assert main(["eval"]) == 0  # new rows still insert into the migrated table
    assert {r["primary_provider"] for r in recent_runs(db)} == {"ollama:m", "extractive"}
