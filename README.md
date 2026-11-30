# SupportSage RAG

A customer support bot that answers from a knowledge base with **hybrid search** (semantic + keyword), **reranking** and **confidence-based escalation to a human**, built with LangChain and LangGraph. Week 2, Project 4 (Customer Support Knowledge Base with Hybrid Search), The Gen Academy.

The knowledge base is a synthetic one for a fictional product, **CloudDesk**: 40 documents (12 FAQs, 8 manuals, 20 resolved tickets).

## What it does
A question goes through hybrid retrieval (Chroma dense search + BM25 keyword search, fused with Reciprocal Rank Fusion), a local cross-encoder reranker, and a confidence gate. If the bot is confident it answers in under 120 words and cites its sources. If not, it escalates to a human and says why.

```
question -> hybrid retrieval -> rerank -> gate (low score?) -> generate answer -> gate (cannot answer?) -> answer
                                              \--------------------> escalate to a human <---------------/
```

## Results (20 evaluation queries, final configuration)
| Measure | Result |
|---|---|
| Answerable queries answered correctly | 13/16 (81%) |
| Correct escalations (ambiguous or unanswerable) | 3/4 (75%) |
| Confident wrong answers where it should have escalated | 1/4 |
| Faithfulness on judged answers | 14/14 (judge not yet fully hand-verified) |
| Hit@5 / MRR | 1.00 / 0.83 |
| p50 / p95 latency | 4.0 s / 10.8 s (target 6 s p95 not reliably met) |

20 queries is a small sample and results vary between runs. Full methodology, per-iteration results, failure analysis and limitations: [docs/evaluation-report.md](docs/evaluation-report.md).

## Setup
Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv if missing. You also need a Nebius Token Factory API key (the project calls models through its OpenAI-compatible API).

```bash
uv sync --extra rerank --extra ui
```

Copy `.env.example` to `.env` and add your key (never commit `.env`):

```bash
cp .env.example .env
```

On Windows PowerShell use `Copy-Item .env.example .env`. If `uv` fails with a TLS certificate error on a managed machine, add `--system-certs`, for example `uv sync --system-certs --extra rerank --extra ui`.

## Run it
Build the index (reads `data/raw/`, calls the Nebius embedding model, about 78 chunks):

```bash
uv run python -m supportsage.indexing
```

Ask a question from the command line:

```bash
uv run python -m supportsage.ask "Can guests edit tasks?"
```

Start the chat UI:

```bash
uv run streamlit run app/streamlit_app.py
```

The UI lets you switch the retrieval mode (dense, hybrid, hybrid with rerank), turn the escalation gate on or off, change its threshold, and open the retrieved sources behind each answer. The first start takes a few seconds while the reranker loads.

Run the tests (69, no network needed):

```bash
uv run pytest
```

Re-run the evaluation (calls Nebius; the held-out split is blocked because it was already run once):

```bash
uv run python eval/run_eval.py --split tuning --iterations it0_baseline,it1_hybrid,it2_rerank
```

## Configuration
Provider settings live in `.env`: `NEBIUS_API_KEY`, `NEBIUS_BASE_URL`, `CHAT_MODEL` (Qwen3-30B-A3B-Instruct-2507), `EMBEDDING_MODEL` (Qwen3-Embedding-8B) and `JUDGE_MODEL` (DeepSeek-V4.1-Flash-1017, used only in the evaluation). Because the endpoint is OpenAI-compatible, another provider can be used by changing these values.

## Repository layout
```
docs/             design, decision log, evaluation report, iteration notes, data dictionary, project document
data/raw/         the 40 synthetic documents
data/eval/        the 20 evaluation queries with gold labels
src/supportsage/  config, ingest, chunking, embeddings, indexing, retrieval, generation, graph, evaluation, ask
app/              Streamlit UI
eval/             evaluation runner and results (CSV and summaries)
tests/            unit tests
```

## Documentation
- [project-document.md](docs/project-document.md): overview, dataset, prompts, how AI tools were used, iterations, learnings
- [evaluation-report.md](docs/evaluation-report.md): metrics, held-out results, failure analysis
- [decision-log.md](docs/decision-log.md): every choice made, with options, evidence and reasons
- [iteration-notes.md](docs/iteration-notes.md): gaps and gains after each iteration
- [design.md](docs/design.md), [implementation-plan.md](docs/implementation-plan.md), [tech-stack.md](docs/tech-stack.md), [data-dictionary.md](docs/data-dictionary.md)

## Known limitations
- Synthetic, clean data; real tickets would be harder.
- The bot can state an unsupported "no" when documents are silent (for example, whether an on-premises version exists).
- The escalation threshold was tuned on very few queries and did not generalise cleanly.
- Latency depends on a hosted API and varied about threefold between runs.
