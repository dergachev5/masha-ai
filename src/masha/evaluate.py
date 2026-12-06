"""Run the evaluation set and store results in SQLite.

Each question in eval/questions.yaml is either *answerable* (the documents
contain the answer) or *unanswerable* (they do not). Scoring:

* answerable   -> correct if the system answered, every expected keyword is in
  the answer, and the expected document is among the cited sources.
* unanswerable -> correct if the system abstained.

Metrics per run: accuracy, correct-abstention rate, false-abstention rate,
fallback frequency, average latency, average input and output tokens per
answer, and citation pass rate (see ``answer_stats``).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from masha.answer import ABSTAINED, ANSWERED, Answer, Assistant

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    primary_provider TEXT NOT NULL,
    fallback_provider TEXT,
    embedder TEXT NOT NULL,
    questions INTEGER NOT NULL,
    accuracy REAL NOT NULL,
    correct_abstention_rate REAL,
    false_abstention_rate REAL,
    fallback_rate REAL NOT NULL,
    avg_latency_s REAL NOT NULL,
    avg_input_tokens REAL,
    avg_output_tokens REAL,
    citation_pass_rate REAL
);
CREATE TABLE IF NOT EXISTS results (
    run_id TEXT NOT NULL REFERENCES runs(run_id),
    question_id TEXT NOT NULL,
    answerable INTEGER NOT NULL,
    status TEXT NOT NULL,
    reason TEXT,
    correct INTEGER NOT NULL,
    provider TEXT,
    fallback_used INTEGER NOT NULL,
    top_score REAL,
    latency_s REAL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    answer TEXT,
    attempts TEXT
);
"""


# Columns added after the first release; _migrate adds them to older databases.
_ADDED_RUN_COLUMNS = ("avg_input_tokens", "avg_output_tokens", "citation_pass_rate")
_RUN_COLUMNS = ("run_id", "started_at", "primary_provider", "fallback_provider", "embedder", "questions",
                "accuracy", "correct_abstention_rate", "false_abstention_rate", "fallback_rate",
                "avg_latency_s", *_ADDED_RUN_COLUMNS)


def answer_stats(attempt_lists: list[list[dict]]) -> dict:
    """Token and citation metrics from each question's model attempts.

    * ``avg_input_tokens`` / ``avg_output_tokens``: tokens per question for
      which a model was called, summed over all its attempts (primary and
      fallback). Questions the relevance threshold stopped before any model
      call are left out. ``None`` if no model was called at all.
    * ``citation_pass_rate``: of the questions where the first model returned
      an answer to check (outcome ``ok`` or ``bad_citations``), the share whose
      citations passed on that first attempt. Errors and ``NOT_IN_SOURCES``
      replies are left out: there was nothing to cite.
    """
    called = [a for a in attempt_lists if a]
    checked = [a[0]["outcome"] for a in called if a[0]["outcome"] in ("ok", "bad_citations")]
    return {
        "avg_input_tokens": _rate(sum(t["input_tokens"] for a in called for t in a), len(called)),
        "avg_output_tokens": _rate(sum(t["output_tokens"] for a in called for t in a), len(called)),
        "citation_pass_rate": _rate(checked.count("ok"), len(checked)),
    }


def _migrate(conn: sqlite3.Connection) -> None:
    """Create the tables, add columns missing from older databases and
    backfill them from the per-question results already stored."""
    conn.executescript(SCHEMA)
    existing = {row[1] for row in conn.execute("PRAGMA table_info(runs)")}
    missing = [c for c in _ADDED_RUN_COLUMNS if c not in existing]
    for column in missing:
        conn.execute(f"ALTER TABLE runs ADD COLUMN {column} REAL")
    if not missing:
        return
    for (run_id,) in conn.execute("SELECT run_id FROM runs").fetchall():
        attempts = [json.loads(r[0] or "[]") for r in
                    conn.execute("SELECT attempts FROM results WHERE run_id = ?", (run_id,))]
        stats = answer_stats(attempts)
        conn.execute("UPDATE runs SET avg_input_tokens = :avg_input_tokens, avg_output_tokens = :avg_output_tokens,"
                     " citation_pass_rate = :citation_pass_rate WHERE run_id = :run_id", {**stats, "run_id": run_id})


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    answerable: bool
    expected_keywords: tuple[str, ...] = ()
    expected_document: str | None = None


def load_questions(path: Path) -> list[Question]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions = []
    for item in data["questions"]:
        questions.append(Question(
            id=str(item["id"]),
            question=item["question"],
            answerable=bool(item.get("answerable", True)),
            expected_keywords=tuple(item.get("expected_keywords", [])),
            expected_document=item.get("expected_document"),
        ))
    ids = [q.id for q in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate question ids in evaluation file")
    return questions


def score(question: Question, answer: Answer) -> bool:
    if not question.answerable:
        return answer.status == ABSTAINED
    if answer.status != ANSWERED:
        return False
    text = answer.text.lower()
    if not all(k.lower() in text for k in question.expected_keywords):
        return False
    if question.expected_document:
        return any(doc == question.expected_document for doc, _ in answer.sources)
    return True


def run_evaluation(assistant: Assistant, questions: list[Question], db_path: Path, embedder: str) -> dict:
    run_id = uuid.uuid4().hex[:12]
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for q in questions:
        answer = assistant.ask(q.question)
        rows.append((q, answer, score(q, answer)))

    answerable = [r for r in rows if r[0].answerable]
    unanswerable = [r for r in rows if not r[0].answerable]
    summary = {
        "run_id": run_id,
        "started_at": started,
        "primary_provider": assistant.primary.name,
        "fallback_provider": assistant.fallback.name if assistant.fallback else None,
        "embedder": embedder,
        "questions": len(rows),
        "accuracy": _rate(sum(c for *_, c in rows), len(rows)),
        "correct_abstention_rate": _rate(sum(a.status == ABSTAINED for _, a, _ in unanswerable), len(unanswerable)),
        "false_abstention_rate": _rate(sum(a.status == ABSTAINED for _, a, _ in answerable), len(answerable)),
        "fallback_rate": _rate(sum(a.fallback_used for _, a, _ in rows), len(rows)),
        "avg_latency_s": _rate(sum(a.latency_s for _, a, _ in rows), len(rows)),
        **answer_stats([[t.__dict__ for t in a.attempts] for _, a, _ in rows]),
    }

    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        _migrate(conn)
        conn.execute(
            f"INSERT INTO runs ({', '.join(_RUN_COLUMNS)}) VALUES ({', '.join(':' + c for c in _RUN_COLUMNS)})",
            summary,
        )
        conn.executemany(
            "INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    run_id, q.id, int(q.answerable), a.status, a.reason, int(correct), a.provider,
                    int(a.fallback_used), a.top_score, a.latency_s,
                    sum(t.input_tokens for t in a.attempts), sum(t.output_tokens for t in a.attempts),
                    a.text, json.dumps([t.__dict__ for t in a.attempts]),
                )
                for q, a, correct in rows
            ],
        )
    return summary


def previous_accuracy(db_path: Path, run_id: str, primary_provider: str,
                      questions: int | None = None) -> float | None:
    """Accuracy of the last earlier run with the same primary provider and,
    if ``questions`` is given, the same number of questions (runs on a
    different evaluation set are not comparable)."""
    if not db_path.exists():
        return None
    sql = "SELECT accuracy FROM runs WHERE run_id != ? AND primary_provider = ?"
    params: list = [run_id, primary_provider]
    if questions is not None:
        sql += " AND questions = ?"
        params.append(questions)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(sql + " ORDER BY started_at DESC, rowid DESC LIMIT 1", params).fetchone()
    return row[0] if row else None


def check_regression(summary: dict, previous: float | None, max_drop: float) -> str | None:
    """Return an error message if accuracy dropped more than ``max_drop``."""
    if previous is None:
        return None
    drop = previous - summary["accuracy"]
    if drop > max_drop:
        return (f"Accuracy regression: {previous:.0%} -> {summary['accuracy']:.0%} "
                f"(drop {drop:.0%}, allowed {max_drop:.0%})")
    return None


def _rate(numerator: float, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


REPORT_COLUMNS = (
    ("started_at", "Started (UTC)"),
    ("primary_provider", "Provider"),
    ("questions", "Q"),
    ("accuracy", "Accuracy"),
    ("correct_abstention_rate", "Correct abst."),
    ("false_abstention_rate", "False abst."),
    ("fallback_rate", "Fallback"),
    ("avg_latency_s", "Latency s"),
    ("avg_input_tokens", "In tok"),
    ("avg_output_tokens", "Out tok"),
    ("citation_pass_rate", "Cit. pass"),
)


def recent_runs(db_path: Path, last: int = 5) -> list[dict]:
    """The ``last`` most recent runs of every primary provider, grouped by
    provider (alphabetical), newest first within a provider."""
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        try:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'runs'").fetchone():
                _migrate(conn)
            rows = conn.execute(
                "SELECT * FROM (SELECT runs.*, ROW_NUMBER() OVER ("
                "  PARTITION BY primary_provider ORDER BY started_at DESC, rowid DESC) AS n FROM runs)"
                " WHERE n <= ? ORDER BY primary_provider, n",
                (last,),
            ).fetchall()
        except sqlite3.OperationalError:  # file exists but no runs table yet
            return []
    return [dict(r) for r in rows]


def format_report(runs: list[dict]) -> str:
    if not runs:
        return "No evaluation runs recorded yet. Run `masha eval` first."

    def cell(key: str, value) -> str:
        if value is None:
            return "-"
        if key == "started_at":
            return str(value).replace("T", " ")[:16]
        if key == "avg_latency_s":
            return f"{value:.2f}"
        if key.endswith("_tokens"):
            return f"{value:.0f}"
        if key.endswith(("rate", "accuracy")):
            return f"{value:.0%}"
        return str(value)

    header = [title for _, title in REPORT_COLUMNS]
    body = [[cell(key, run.get(key)) for key, _ in REPORT_COLUMNS] for run in runs]
    widths = [max(len(row[i]) for row in [header, *body]) for i in range(len(header))]
    numeric = [i >= 2 for i in range(len(header))]

    def line(row: list[str]) -> str:
        return "  ".join(c.rjust(w) if num else c.ljust(w) for c, w, num in zip(row, widths, numeric)).rstrip()

    return "\n".join([line(header), line(["-" * w for w in widths]), *map(line, body)])
