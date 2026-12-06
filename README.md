MASHA is a self-checking engineering assistant: it cites its sources, says "I don't know" when the documents don't have the answer, and tests itself after every change.

**Latest results** — 2026-12-06, MacBook Pro (Apple M5 Max, 128 GB), 36 questions
(26 answerable, 10 unanswerable), run by the `masha_evaluate_models` Airflow Dag:

**Best result:** `ollama:qwen3:8b`: 35 of 36 questions correct, 10 of 10 unanswerable questions abstained, 1 of 26 answerable questions wrongly abstained, 25 of 27 answers passed the citation check on the first try.

| Model | Accuracy | Correct abstention | False abstention | Citation pass rate | Avg tokens in / out | Avg latency |
|---|---|---|---|---|---|---|
| `ollama:qwen3:8b` | **97% (35/36)** | **100% (10/10)** | **4% (1/26)** | **93% (25/27)** | 597 / 213 | 2.76 s |
| `ollama:qwen3-coder:30b` | 89% (32/36) | 100% (10/10) | 15% (4/26) | 81% (22/27) | 595 / 37 | 0.58 s |
| `extractive` (no LLM, baseline) | 83% (30/36) | 70% (7/10) | 4% (1/26) | 100% (28/28) | 0 / 0 | 0.03 s |

Each model answered alone, with no cloud fallback. Embeddings: `nomic-embed-text`,
`MIN_RELEVANCE=0.50`. Citation pass rate: share of the model's answers whose
quotes passed verification on the first try. Tokens are per question that
reached a model; qwen3:8b's output includes its reasoning tokens. Every LLM
false abstention was an answer rejected by the quote check (quote missing, or
longer than 25 words), not a missed fact. Strict citation checks cost some
answers, by design.

**The quote check also stopped two answers to questions the documents can't
answer.** Both are near-miss traps, and in both cases the model answered instead
of replying `NOT_IN_SOURCES`:

| Trap question | Model | Why the answer was rejected |
|---|---|---|
| What is the maximum surface temperature for applying sealant? (the guide gives only a minimum) | `qwen3-coder:30b` | `[S2]` had no quote |
| What diameter are the anchor bolts? (the guide gives only the torque) | `qwen3:8b` | all four quotes were shortened with "..." and so were not verbatim |

Without the check, both would have been returned as cited answers. With it,
Masha abstained, so both LLMs score 10/10 on unanswerable questions. Those two
abstentions are owed to the check, not to the models. Note that the check
caught *format* violations here (a missing quote, an abbreviated quote): it
proves the quoted words exist in the source, not that they support the
answer. Source: the run of 2026-12-06 19:18 UTC; every rejected attempt and
its reason is recorded in the `attempts` column of the local results database.

Reproduce: `masha eval && masha report`. Details:
[Evaluation](docs/concepts/evaluation.rst), [Abstention](docs/concepts/abstention.rst).

# MASHA AI

**Multi-model Assistant for Search and Hybrid Automation**

Airflow-powered documentation intelligence and LLM evaluation. MASHA turns
engineering documents (specifications, installation guides, technical manuals)
into an assistant named **Masha** that:

- answers with **page-level citations and verbatim quotes**
  (`nw200-installation-guide.md, p. 3 "Tighten anchor bolts to 85 N·m…"`), and
  rejects any answer whose quote is not word for word in the cited page;
- **abstains** when the documents don't contain the answer, instead of guessing;
- answers with a **local model first** (Ollama) and calls a **cloud model** only
  when the local answer can't be verified;
- is **evaluated automatically** after every document change, with a regression
  gate that fails the pipeline if answer quality drops.

## How it works

```
data/documents/ ──► Airflow: masha_ingest_documents ──► ChromaDB
                       (extract → chunk → embed → index)
                                   │ updates asset masha://vector-store
                                   ▼
                    Airflow: masha_evaluate_models ──► SQLite metrics
                       (eval set → accuracy, abstention, fallback → regression gate)

Question ──► retrieve ──► local model ──► validated, cited answer
               │              └─ fails / bad citations ──► cloud model
               └─ nothing relevant ──► abstain (no model called, no cost)
```

## Quick start (offline, 2 minutes)

No models, no API keys. Uses built-in hash embeddings and an extractive answerer.

```bash
git clone https://github.com/dergachev5/masha-ai.git
cd masha-ai
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

export EMBEDDINGS=hash LLM_PROVIDER=extractive
masha ingest
masha ask "What torque should the anchor bolts be tightened to?"
```

```
(nw200-installation-guide.md, p. 3) "Tighten anchor bolts to 85 N·m using a calibrated torque wrench, and mark each bolt with paint after torquing."

-- answered by extractive
```

Ask something the documents don't cover:

```bash
masha ask "How many years is the manufacturer warranty on glass units?"
# I can't give a reliable answer: the indexed documents do not contain this information.
```

## Local models with Ollama

```bash
ollama pull nomic-embed-text
ollama pull qwen3-coder:30b
ollama pull qwen3:8b  # used by the evaluation (EVAL_PROVIDERS)
export EMBEDDINGS=ollama LLM_PROVIDER=ollama
masha ingest          # re-index: the embedding model changed
masha ask "How long does SX-50 sealant take to reach full cure?"
```

Add a cloud fallback (used only when needed):

```bash
export LLM_FALLBACK=claude ANTHROPIC_API_KEY=...   # or openai + OPENAI_API_KEY
```

## Run the pipeline in Airflow

Requires Docker. Ollama runs on the host.

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080, enable `masha_ingest_documents` and trigger it.
`masha_evaluate_models` starts automatically when ingest finishes.
The UI listens on `127.0.0.1` only: in this development setup every user is an
admin, so it is not exposed to the local network.

## Evaluation

```bash
export EVAL_PROVIDERS=extractive,ollama:qwen3-coder:30b,ollama:qwen3:8b
masha eval
masha report
```

Runs the 36 questions in `eval/questions.yaml` (10 of them deliberately
unanswerable, most of those near-miss traps) once per model and records
accuracy, correct and false abstention rates, fallback rate, latency, tokens
per answer and citation pass rate in `data/eval_results.sqlite`. Exits with
code 1 if any model's accuracy dropped more than 5 points since its previous
run on the same question set. `masha report` shows the last runs of every
model.

## Documentation

Full docs live in [`docs/`](docs/) (Sphinx, reStructuredText):

- [Getting started](docs/tutorials/getting-started.rst)
- [Switch or combine answering models](docs/how-to/switch-provider.rst)
- [Add your own documents](docs/how-to/add-documents.rst)
- [Troubleshooting](docs/how-to/troubleshooting.rst)
- [Architecture and design decisions](docs/concepts/architecture.rst)
- [Abstention](docs/concepts/abstention.rst) · [Evaluation](docs/concepts/evaluation.rst)
- [Configuration reference](docs/reference/configuration.rst)

Build locally:

```bash
pip install -e ".[docs]"
sphinx-build -W docs docs/_build/html
```

## Project layout

```
dags/            Airflow Dags (ingest, evaluate)
src/masha/       Python package: extract, chunk, embeddings, store, llm, citations, answer, evaluate, cli
data/documents/  Sample documents (fictional NW-200 curtain wall system)
eval/            Evaluation questions
docs/            Sphinx documentation; docs/examples/ are executed by the tests
tests/           pytest suite, runs fully offline
```

## Status

v1 (package version 0.1.0), feature-frozen. Planned: semantic citation validation (does the source support
the sentence?), evaluation trend charts, PDF sample set.

## Feedback welcome

Reviews of the documentation are especially welcome: unclear steps, missing
context, examples that don't work as written. So are questions the evaluation
set should include, especially near-miss traps, and ways an answer could get
past the citation checks. Please
[open an issue](https://github.com/dergachev5/masha-ai/issues) or a pull
request. Pull requests follow [AGENTS.md](AGENTS.md): tests and the docs build
must pass, and abstention and citation checks are never weakened to raise
accuracy.

The sample documents describe a fictional system. Don't use their values for
real work.
