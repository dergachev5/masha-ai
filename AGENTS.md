# Instructions for coding agents

This file is read by coding agents (Codex, Cline, Claude Code and others).
Follow it for every change in this repository.

## Project

MASHA turns engineering documents into a cited, self-checking assistant.
Airflow 3 Dags in `dags/` call the `masha` package in `src/masha/`.
Read `docs/concepts/architecture.rst` before changing structure.

## Rules

1. Run the tests before you finish: `pytest -q`. All must pass. Tests run
   offline; never add a test that needs Ollama, network or API keys.
2. If you change behavior, update the matching page in `docs/` in the same
   change. If you add a setting, add it to `config.py`, `.env.example` and
   `docs/reference/configuration.rst`.
3. Build the docs with warnings as errors: `sphinx-build -W docs docs/_build/html`.
4. Every script in `docs/examples/` must run (`tests/test_docs_examples.py`).
5. Keep Dag files thin: import from `masha` inside tasks, put logic in the
   package so it can be tested without Airflow.
6. Never weaken abstention or citation validation to raise accuracy. If the
   evaluation gets worse, report it.
7. Never commit `.env`, API keys, `data/chroma/` or `*.sqlite`.
8. Do not add real or confidential documents to `data/documents/`.

## Useful commands

```bash
pip install -e ".[dev,docs]"
EMBEDDINGS=hash LLM_PROVIDER=extractive masha ingest
EMBEDDINGS=hash LLM_PROVIDER=extractive masha eval
pytest -q
sphinx-build -W docs docs/_build/html
```
