import sqlite3

from masha.answer import Assistant
from masha.evaluate import check_regression, load_questions, previous_accuracy, run_evaluation
from masha.llm import ExtractiveProvider

from conftest import ROOT


def test_eval_file_is_valid_and_has_unanswerable_questions():
    questions = load_questions(ROOT / "eval" / "questions.yaml")
    unanswerable = [q for q in questions if not q.answerable]
    assert len(questions) >= 36
    assert len(unanswerable) >= 8
    assert 0.15 <= len(unanswerable) / len(questions) <= 0.35


def test_run_is_recorded_in_sqlite(store, tmp_path):
    db = tmp_path / "results.sqlite"
    questions = load_questions(ROOT / "eval" / "questions.yaml")
    summary = run_evaluation(Assistant(store, ExtractiveProvider()), questions, db, "hash")

    assert summary["questions"] == len(questions)
    assert 0 <= summary["accuracy"] <= 1
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM results").fetchone()[0] == len(questions)
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1


def test_offline_baseline_is_reasonable(store, tmp_path):
    """Guards the offline baseline used by CI. If this fails after a change,
    retrieval or chunking got worse."""
    questions = load_questions(ROOT / "eval" / "questions.yaml")
    summary = run_evaluation(Assistant(store, ExtractiveProvider()), questions, tmp_path / "r.sqlite", "hash")
    assert summary["accuracy"] >= 0.6
    assert summary["correct_abstention_rate"] >= 0.66


def test_regression_gate():
    assert check_regression({"accuracy": 0.80}, previous=0.90, max_drop=0.05) is not None
    assert check_regression({"accuracy": 0.88}, previous=0.90, max_drop=0.05) is None
    assert check_regression({"accuracy": 0.10}, previous=None, max_drop=0.05) is None


def test_previous_accuracy_ignores_other_providers(store, tmp_path):
    db = tmp_path / "r.sqlite"
    questions = load_questions(ROOT / "eval" / "questions.yaml")[:3]
    first = run_evaluation(Assistant(store, ExtractiveProvider()), questions, db, "hash")
    second = run_evaluation(Assistant(store, ExtractiveProvider()), questions, db, "hash")
    assert previous_accuracy(db, second["run_id"], "extractive") == first["accuracy"]
    assert previous_accuracy(db, second["run_id"], "ollama:x") is None
