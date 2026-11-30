# SupportSage RAG: Implementation Plan

Companion to [design.md](design.md). Work proceeds in stages. Each stage has a goal, concrete steps, a "done when" check, and the deliverable it feeds. Default pace: finish a stage, explain it, wait for the user's OK.

> Dates: the certification deadline is **11 Nov 2026** (the Builder of the Week cutoff has passed), so stages are ordered to produce a submittable result early.

## Stage overview

| # | Stage | Output |
|---|---|---|
| 0 | Prerequisites check | Confirmed tools and Nebius access |
| 1 | Project scaffold | `uv` project, config, `.env.example`, `.gitignore`, git repo |
| 2 | Synthetic corpus | ~40 CloudDesk documents in `data/raw/` |
| 3 | Ingestion and cleaning | `ingest.py` producing clean documents with metadata |
| 4 | Chunking and indexing | Fixed-size chunks; Chroma and BM25 indexes |
| 5 | Retrieval: dense baseline, hybrid, rerank | `retrieval.py` with switchable dense / hybrid / hybrid+rerank modes |
| 6 | LangGraph flow and generation | Baseline flow first, escalation gate added as iteration 3 |
| 7 | Evaluation and iterations | 20 labelled queries; metrics per iteration 0–3 (4 optional) |
| 8 | Streamlit UI (bonus) | Chat front end with citations and escalation banner |
| 9 | Documentation | Google Doc content and evaluation report |
| 10 | Demo and submission | Video, GitHub push, form submission |

## Stage 0: Prerequisites check
**Goal:** know the environment works before writing code.
- Confirm `uv` and Git work. Python on this machine is only the Store stub, so let `uv` install Python 3.12.
- User creates a Nebius API key and stores it in a local `.env` (never pasted in chat, never committed).
- **[VERIFY]** Nebius: list available chat and embedding models; check the OpenAI-compatible `base_url`; make one test chat call and one test embedding call; note embedding dimension and rate limits.
- Decide: Nebius embeddings or local BGE fallback.

**Status (2026-11-11): complete.** Nebius calls work after the Token Factory balance was sorted out. Models chosen: `Qwen/Qwen3-30B-A3B-Instruct-2507` (chat, provisional) and `Qwen/Qwen3-Embedding-8B` (embeddings). See decision-log.md D-006 to D-008 and evidence-nebius-model-tests.md.

**Done when:** one chat call and one embedding call succeed, or the fallback is chosen.

## Stage 1: Project scaffold
- `git init`, `uv init`, Python 3.12, dependencies in `pyproject.toml`: langchain, langchain-openai, langchain-community, langchain-chroma, langchain-text-splitters, langchain-experimental, langgraph, rank-bm25, sentence-transformers, pydantic, pandas, python-dotenv, streamlit, pytest.
- Create the folder layout from design.md §7.
- `config.py` reads provider, `base_url`, model names and thresholds from `.env`.
- `.env.example` with placeholders only; `.gitignore` covering `.env`, `.chroma/`, `.venv/`, caches.
- Short README with setup steps.

**Status (2026-11-11): complete.** `uv sync` works (Python 3.12), 4 unit tests pass, `config.py` loads the Nebius settings without exposing the key, `.env` is git-ignored, and a local git repo is initialised (nothing committed yet). The reranker (`sentence-transformers`, pulls in PyTorch) and Streamlit are optional extras installed in stages 5 and 8. Chroma is included as the vector store; the formal choice is still pending as D-016.

**Done when:** `uv sync` works and `config.py` loads settings without exposing secrets.

## Stage 2: Synthetic corpus
- Define the fictional product **CloudDesk** and its product areas (e.g. accounts and billing, integrations, notifications, permissions, performance, exports).
- Write ~12 FAQs, ~8 manuals, ~20 resolved tickets, each with metadata (`doc_type`, `product_area`, `updated_at`, `source_id`).
- Seed the corpus with the cases the evaluation needs: error codes and ticket IDs (exact match), phrasing that differs from the docs (vocabulary mismatch), answers spread over several docs (multi-doc), and topics deliberately absent (unanswerable).
- Do not reuse ShopEasy content.

**Status (2026-11-11): complete.** 40 documents written to `data/raw/` (12 FAQs, 8 manuals, 20 tickets). A validation script confirmed unique IDs and complete front matter. Documented in [data-dictionary.md](data-dictionary.md), including the seeded test conditions. See decision-log.md D-017.

**Done when:** corpus is in `data/raw/`, and a short data dictionary describes it.

## Stage 3: Ingestion and cleaning
- Loaders for Markdown/JSON, cleaning rules (strip markup, boilerplate, decode entities, normalise whitespace).
- Metadata attached to every document.
- Content hashing so re-runs skip unchanged files.
- Unit tests for the cleaning rules.

**Status (2026-11-11): complete.** `src/supportsage/ingest.py` loads and cleans all 40 documents (12 FAQ, 8 manual, 20 ticket; about 24,800 characters in total). 17 unit tests pass. A first run reports 40 new documents and a second run reports 40 unchanged, which is the freshness mechanism (a hash manifest in `.cache/`). See decision-log.md D-018. Run it with `uv run python -m supportsage.ingest`.

**Done when:** `ingest` produces the expected number of clean documents and the tests pass.

## Stage 4: Chunking and indexing
- Fixed-size recursive splitter (start 500 chars / 100 overlap). One strategy only; the semantic chunker is an optional iteration 4 in stage 7.
- Embed chunks with the one chosen embedding model and persist to Chroma.
- Build the BM25 index from the same chunks.
- Cache embeddings to save credits.
- Record chunk counts and size statistics for the report.

**Status (2026-11-11): complete.** Chunking (`chunking.py`), cached Nebius embeddings (`embeddings.py`) and the index builder (`indexing.py`) are in place; 27 unit tests pass offline. The real build produced 78 chunks from 40 documents (average 319 characters) and 78 embedding calls; a rebuild is served from the cache. Chroma and BM25 both return relevant sources on spot-check queries. One gap found: 8 ticket-title-only chunks (see decision-log.md D-009). BM25 tokenisation is in D-019. Rebuild with `uv run python -m supportsage.indexing`. (The plan originally said "both strategies"; it is one strategy, per D-004.)

**Done when:** both strategies are indexed and a basic similarity query returns sensible chunks.

## Stage 5: Retrieval: dense baseline, hybrid, rerank
- Build the retrievers so the mode is switchable by config: `dense` (iteration 0 baseline), `hybrid` (BM25 + dense with weighted RRF, top-k ≈ 20, iteration 1), and `hybrid_rerank` (local cross-encoder down to 4–5 chunks, iteration 2).
- Expose scores for each stage (needed for confidence and for the comparison tables).
- Smoke test on one exact-identifier and one paraphrased query in each mode.

**Status (2026-11-13): complete.** `retrieval.py` provides `dense`, `hybrid` (own weighted RRF over dense + `rank_bm25`) and `hybrid_rerank` (local MiniLM cross-encoder), each returning per-stage scores and timings. 38 unit tests pass. A smoke test on three real queries ran all three modes; rerank takes about 280 ms per query after the first load. See decision-log.md D-020. Note for stage 7: query embeddings are cached, so latency runs must use uncached queries.

**Done when:** all three modes run and return scored, cited chunks.

## Stage 6: LangGraph flow and generation
- Graph nodes: `retrieve`, `rerank`, `grade`, `generate`, `escalate` (design.md §4). Build the baseline path first (`retrieve` → `generate`); add `rerank` and the `grade`/`escalate` gate as they become their own iterations.
- Grounded prompt: answer only from provided chunks, cite sources, say so when the context is insufficient. Prompts stored in the repo (they are required content for the project document).
- Confidence grading: top rerank score, score gap, LLM relevance check.
- Structured output: `answer`, `citations`, `self_confidence`.
- Timing recorded per node.
- Tests for routing: an answerable query answers; an unanswerable one escalates.

**Status (2026-11-13): complete.** `prompts.py`, `generation.py` (structured `Answer` via `json_schema`) and `graph.py` (LangGraph: retrieve, retrieval gate, generate, answer gate, escalate) are built. `SupportBot.ask()` returns route, answer, citations, confidence, reason, per-chunk scores and timings. The gate is off by default (iterations 0-2) and needs `mode="hybrid_rerank"`; the threshold is a placeholder until iteration 3. 48 unit tests pass. A live smoke test of three configurations on five development queries answered, cited and escalated as expected; typical total latency was 1-4 s after the cold start (the first reranker call took 24 s). See decision-log.md D-021 and the labelling note in data-dictionary.md. The LLM relevance check is deferred.

**Done when:** the flow answers with citations or escalates, on hand-picked examples.

## Stage 7: Evaluation and iterations
- Write `data/eval/queries.json`: 20 queries by category (design.md §6) with gold answers or gold chunk IDs, tagged **15 tuning / 5 held-out**. **Write the gold labels before running the system.**
- `run_eval.py`: runs the queries end to end for a chosen mode and records answer, sources, route, latency.
- LLM judge for faithfulness; hand-check a subset and record agreement.
- Run the iterations in order, and after each one record metrics and write the gaps that motivate the next (this becomes the "iterations tried" section of the project document):
  0. **Baseline:** fixed chunks, dense only, no rerank, no escalation.
  1. **Hybrid:** add BM25 + RRF.
  2. **Rerank:** add the cross-encoder; record the MRR gain against the added latency.
  3. **Escalation:** add the confidence gate; record hallucination rate on unanswerable queries, FCR and correct-escalation rate.
  4. **Optional, only if time remains:** semantic chunking vs. fixed.
- Tune weights and the escalation threshold on the 15 tuning queries only, record the chosen values, then run the 5 held-out queries once at the end.
- Output CSV and Markdown tables to `eval/results/`: per-iteration metrics, per-query table, FCR, correct-escalation rate, hallucination rate, faithfulness, hit rate@k, MRR, p50/p95 latency.
- Failure analysis for every failed query.

**Status (2026-11-28): partly done.** Built and unit-tested (62 tests pass): the 20 draft queries with gold labels (`data/eval/queries.json`, 15 tuning / 5 held-out), the metrics and outcome classification, the LLM judge (DeepSeek, D-013), a no-query-cache embedding mode for honest latency, and an approval guard that refuses to run while the query file is a DRAFT. **Not done:** the command-line runner (`eval/run_eval.py`), the owner's review and approval of the queries, any evaluation run, the judge hand-check, and the results tables. See decision-log.md D-013, D-022, D-023.

**Status (2026-11-28): complete, except the judge hand-check.** Iterations 0 to 3b ran on the 15 tuning queries; the gate threshold was frozen at -3.0 (D-012); the 5 held-out queries were run once for iterations 0 to 3 (marker file `eval/results/HELDOUT_RUN.json` blocks reruns). Results and the failure analysis are in [evaluation-report.md](evaluation-report.md) and [iteration-notes.md](iteration-notes.md); the tables are in `eval/results/`. Targets were reported as met or not met: FCR and hit rate met; correct-escalation (3/4), hallucination (1/4) and latency p95 not met. **Still needed from the owner:** hand-check `eval/results/judge_review.csv`, then run `uv run python eval/make_judge_review.py --score`.

**Done when:** all tables are generated and every target in design.md §3 is reported as met or not met.

## Stage 8: Streamlit UI (bonus)

**Status (2026-11-28): complete.** `app/streamlit_app.py` runs with `uv run streamlit run app/streamlit_app.py`; tried in a browser with an answered and an escalated question. See decision-log.md D-029.

- Chat interface calling the LangGraph flow.
- Shows answer, citations, confidence and an escalation banner; sidebar toggle for retrieval strategy.
- Demo-friendly example questions.

**Done when:** the app runs locally and demonstrates one answered and one escalated query.

## Stage 9: Documentation

**Status (2026-11-28): drafted.** The Google Doc content is in [project-document.md](project-document.md) (overview, dataset, prompts, how AI tools were used, iterations, results, learnings). To finish: paste it into a Google Doc, add the GitHub and video links, and fill in the judge hand-check numbers (two placeholders marked [FILL IN]). The evaluation metrics document is [evaluation-report.md](evaluation-report.md).

Prepare content for the **Google Doc** (the user pastes it in or creates it):
- Project overview and one-liner
- Datasets used (the synthetic corpus and how it was built)
- Prompts and agent instructions (from the repo)
- Iterations tried (chunk sizes, thresholds, retrieval weights, what changed and why)
- Learnings and observations
- The evaluation metrics document: 20-query table, resolution metrics, chunking and rerank comparisons, failure analysis
- How AI coding tools (Claude Code) were used

## Stage 10: Demo and submission

**Status (2026-11-28): prepared, not submitted.** README polished, a `supportsage.ask` command added, a demo script ([demo-script.md](demo-script.md)) and a [submission-checklist.md](submission-checklist.md) written, and the repository scanned for secrets (none found). Nothing is committed or pushed; that needs the owner's go-ahead. The video, Google Doc, GitHub repo and form are the owner's steps.

- Demo video of 5 minutes or less, with a script: what was built; one answered query with citations; one exact-identifier query (BM25 win); one escalation; the metrics table; how Claude Code was used.
- README polished with setup and run steps; no secrets in the repo.
- Create the GitHub repo and push (needs the user's go-ahead).
- Submit the Google Form with the doc link, video and GitHub link.

## Documentation checkpoints (when findings and decisions are written down)

Findings are recorded **immediately after each evaluation run and before the next change is started**, never in bulk at the end.

| Checkpoint | What is written | Where |
|---|---|---|
| After each iteration run (0, 1, 2, 3, optional 4) | Metrics table for that iteration; gaps observed (with the failing queries); the change it motivates | `eval/results/` and a short "Iteration N" section in `docs/iteration-notes.md` |
| Right after the next iteration run | Gain versus the previous iteration (the numbers, and the cost in latency or credits) | Same notes file |
| At every choice between options | A decision entry: options, evidence, decision, reason, who proposed it | `docs/decision-log.md` |
| End of stage 7 | Failure analysis and held-out results | Evaluation report |
| Stage 9 | Notes and decision log are condensed into the Google Doc | Google Doc |

Rules for the decision log:
- An entry is written at the moment of the choice, using real numbers from this project.
- A choice made before any data exists is marked **Provisional**, with the result that would change it.
- Where Claude Code proposed an option, the entry says so. The video demo is also expected to describe how AI coding tools were used.

## Submission checklist
- [ ] Working support bot with hybrid search
- [ ] Confidence-based escalation to a human
- [ ] 20 queries tested, with resolution metrics (FCR)
- [ ] Decision log with an evidence-backed entry for every choice
- [ ] Iteration table (baseline → hybrid → rerank → escalation) with gaps and gains
- [ ] Held-out query results reported separately
- [ ] (Optional) Semantic vs. fixed chunking comparison
- [ ] Faithfulness and latency measured against stated targets
- [ ] Failure analysis
- [ ] Google Doc (overview, datasets, prompts, iterations, learnings) plus evaluation metrics document
- [ ] Video demo (5 minutes or less)
- [ ] GitHub repo with README and no secrets
- [ ] Streamlit chatbot UI (bonus)
- [ ] Form submitted

## Working agreements
- Secrets stay in `.env`; I never ask the user to paste a key into chat.
- Nothing is pushed to GitHub or submitted without the user's explicit OK.
- Stage-by-stage pause for review, unless the user chooses to build everything at once.
