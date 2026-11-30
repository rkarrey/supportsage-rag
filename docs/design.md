# SupportSage RAG: Design

Week 2, Project 4: Customer Support Knowledge Base with Hybrid Search. Track: LangChain + LangGraph.

> Items marked **[ASSUMPTION]** are defaults I chose and can change. Items marked **[VERIFY]** must be checked before they are relied on.

## 1. One-liner (Primer)
My RAG app helps **support agents and customers** answer **how-to, troubleshooting and policy questions** from **a ~40-document CloudDesk support knowledge base (FAQs, manuals, resolved tickets)** in **a Streamlit chat widget** with **≥90% faithfulness**, **p95 latency ≤ 6 s**, and **escalation to a human whenever confidence is low**.

## 2. Framework fields

| Field | Decision |
|---|---|
| Use case | A support agent or customer asks a product question in a chat widget. The bot answers with citations, or escalates to a human when it cannot answer reliably. |
| Corpus | **[ASSUMPTION]** Fictional SaaS product "CloudDesk" (a project-management tool). About 40 synthetic English documents: ~12 FAQs, ~8 product manuals, ~20 resolved tickets. Markdown/JSON, owned by a fictional support-ops team. Deliberately different from the instructor's ShopEasy data. |
| Ingestion + cleaning | Load files with LangChain loaders, strip markup and boilerplate (headers, signatures, ticket noise), normalise whitespace and entities, attach metadata (`doc_type`, `product_area`, `updated_at`, `source_id`). |
| Ingestion + freshness | A single `ingest` command rebuilds both indexes. Stated cadence: weekly re-index, with a manual trigger on document change. Freshness SLA: content searchable within 1 hour of re-index. Content hashes skip unchanged files. |
| Chunking + embedding | **Fixed-size recursive chunking** (e.g. 500 chars, 100 overlap), chosen for simplicity, predictable size and cheap indexing on short support documents. One Nebius embedding model **[VERIFY availability and dimension]**, with local BGE only as a fallback if Nebius fails. Chunk size is chosen to fit the model's capacity. Semantic chunking is an optional last iteration (see §6). |
| Retrieve | Chroma (dense) + BM25 (sparse), fused by weighted RRF (`EnsembleRetriever`), top-k ≈ 20 candidates, then local cross-encoder rerank to top 4–5 for generation. Built up iteratively from a dense-only baseline (see §6). |

> **What the brief requires vs. what we add.** Project 4 requires hybrid retrieval, a confidence-based fallback, and 20 evaluated queries. It does **not** require comparing options for ingestion, chunking or embedding (the chunking comparison is a Project 2 requirement). We use one choice for ingestion, chunking and embedding, and compare options only for retrieval and reranking, where it is cheap and maps to brief requirements. The documentation's "iterations tried" section is filled from these iterations.

## 3. Targets (success criteria)

| Metric | Target | How measured |
|---|---|---|
| Faithfulness | ≥ 90% of answered queries grounded in retrieved chunks | LLM judge over 20 queries, spot-checked by hand |
| First-contact resolution (FCR) | Reported, no hard target; aim ≥ 60% | Resolved without escalation **and** judged correct |
| Correct escalation rate | ≥ 90% of unanswerable queries escalate | Unanswerable subset of the 20 queries |
| Hallucination on unanswerable | 0 confident wrong answers | Same subset |
| Latency | p95 ≤ 6 s end to end | Timed per query, p50/p95 reported |
| Retrieval quality | Hit rate@k and MRR reported | Labelled gold chunks per query |

## 4. Architecture

```
            ┌──────────────┐
 docs ─────►│ ingest/clean │──► chunk (fixed | semantic) ──► embed ──► Chroma
            └──────────────┘                          └──────────────► BM25 index

 question ─► LangGraph:
   retrieve (dense + BM25, RRF) ─► rerank (cross-encoder) ─► grade confidence
        ├─ confident ─► generate answer + citations ─► faithfulness guard ─► reply
        └─ not confident ─► escalate (human handoff message + reason)
```

### LangGraph state and nodes
State: `question`, `candidates`, `reranked`, `confidence`, `answer`, `citations`, `route`, `timings`.

| Node | Role |
|---|---|
| `retrieve` | Dense + BM25 + RRF, returns ~20 candidates with scores |
| `rerank` | Cross-encoder rescoring, keeps top 4–5 |
| `grade` | Computes confidence from top rerank score, score gap, and an LLM relevance check. Chooses `answer` or `escalate`. |
| `generate` | Nebius chat model, structured output (`answer`, `citations`, `self_confidence`). Answers only from provided chunks. |
| `escalate` | Returns a "routing you to a human agent" message with the reason and the closest sources |

### Refusal ("I don't know") design
Designed first. Escalation triggers when any of these hold: low top rerank score, no chunk clears the relevance check, the generator reports it cannot answer from context, or the query is out of scope. The thresholds are tuned on the evaluation set and the chosen values are documented. **[ASSUMPTION]** a single threshold plus an LLM relevance check is enough; revisit if the unanswerable subset leaks.

## 5. Components

| Concern | Choice | Notes |
|---|---|---|
| Config | One `config.py` reading `.env` | Provider, model names and `base_url` set here so Nebius, OpenAI or Ollama can be swapped |
| LLM client | `ChatOpenAI` pointed at Nebius | **[VERIFY]** OpenAI-compatible endpoint and model names |
| Embeddings | `OpenAIEmbeddings`-style client at Nebius, fallback local BGE | **[VERIFY]** may need `check_embedding_ctx_length=False` |
| Vector store | Chroma, persisted to `.chroma/` | One collection per chunking strategy |
| Sparse | `rank-bm25` via `BM25Retriever` | Built from the same chunks |
| Reranker | `sentence-transformers` cross-encoder, local | First run downloads the model |
| UI | Streamlit | Answer, citations, confidence, escalation banner, strategy toggle |

## 6. Evaluation design

**Query set: 20 support-style queries**, each with a category and a gold answer or gold source chunk.

| Category | Count | Purpose |
|---|---|---|
| Direct answerable | 7 | Baseline retrieval and generation |
| Exact-identifier (error codes, ticket IDs) | 3 | Shows where BM25 beats dense |
| Paraphrased / vocabulary mismatch | 3 | Shows where dense beats BM25 |
| Multi-document | 3 | Needs facts from more than one source |
| Ambiguous | 2 | Should clarify or escalate sensibly |
| Unanswerable / out of scope | 2 | Must escalate, never hallucinate |

**Iteration process.** We build the system in steps. After each step we run the same queries, record the metrics, and write down the gaps that motivate the next step. This produces the "iterations tried" content for the project document.

| Iteration | Change | What we record |
|---|---|---|
| 0. Baseline | Fixed chunks, dense retrieval only, no rerank, no escalation | Baseline metrics and gaps (e.g. exact IDs and error codes missed, wrong answers on unanswerable queries) |
| 1. Hybrid | Add BM25 with RRF fusion | Hit rate@k and MRR change, especially on exact-identifier queries |
| 2. Rerank | Add the local cross-encoder | Precision (MRR) gain vs. added latency |
| 3. Escalation | Add the confidence gate | Hallucination rate on unanswerable queries, FCR, correct-escalation rate |
| 4. Optional | Semantic chunking, only if time remains | Hit rate@k and MRR vs. fixed chunking |

**Outputs (each produces a table):**
1. **Per-iteration metrics:** hit rate@k, MRR, faithfulness, FCR, latency for iterations 0–3 (and 4 if run).
2. **End-to-end table:** per query: retrieved sources, answer, faithfulness pass/fail, resolved or escalated, latency.
3. **Failure analysis:** for each failed query, where retrieval or generation failed and why.

**Overfitting guard.** The 20 queries are split into **15 tuning queries** (used to choose weights and thresholds) and **5 held-out queries** (run once at the end, never tuned on). Results are reported for both groups. If time forces tuning on all 20, the report says so plainly.

**Metrics:** FCR, correct-escalation rate, hallucination rate, faithfulness %, hit rate@k, MRR, p50/p95 latency.

**Judge safeguards:** LLM-judge scores are spot-checked by hand on a subset, and the judge prompt is stored in the repo.

## 7. Repository layout

```
supportsage-rag/
├── docs/                    design.md, implementation-plan.md, tech-stack.md, later: eval report, project doc draft
├── data/
│   ├── raw/                 synthetic CloudDesk docs (faqs/, manuals/, tickets/)
│   └── eval/                queries.json (20 queries with gold labels)
├── src/supportsage/
│   ├── config.py
│   ├── ingest.py            load, clean, metadata
│   ├── chunking.py          fixed (semantic optional)
│   ├── indexing.py          Chroma + BM25 build
│   ├── retrieval.py         hybrid + rerank
│   ├── graph.py             LangGraph flow
│   └── generation.py        prompts, structured output
├── eval/
│   ├── run_eval.py          runs the 20 queries
│   ├── experiments.py       chunking / retrieval / rerank comparisons
│   └── results/             CSV + Markdown tables
├── app/streamlit_app.py
├── tests/
├── .env.example
├── pyproject.toml
└── README.md
```

## 8. Requirement coverage (brief → where it is satisfied)

| Brief requirement | Where |
|---|---|
| One-liner with faithfulness target and latency ceiling | §1, §3 |
| Framework fields filled | §2 |
| Hybrid retrieval | §4, `retrieval.py` |
| Reranking (engineer add-on) | §4, experiment 3 |
| Confidence-based escalation, no hallucination | §4 refusal design |
| 20 real-world-style queries with metrics, FCR | §6 |
| Iterative improvement with baseline, gaps and gains (documentation: "iterations tried") | §6 iteration process |
| Chunking strategy comparison (a Project 2 requirement, not Project 4) | Optional iteration 4 only |
| Cited answers | `generation.py` structured output |
| Bonus chatbot UI | `app/streamlit_app.py` |
| Google Doc (overview, datasets, prompts, iterations, learnings) | Implementation plan, stage 9 |
| Demo video ≤ 5 min | Implementation plan, stage 10 |
| GitHub link with code | Implementation plan, stage 10 |

## 9. Risks and open questions

| Risk / question | Mitigation |
|---|---|
| Nebius endpoint, model names or embedding limits differ from assumptions | Verify in stage 1; keep provider in config; local fallbacks |
| Credits run out during evaluation | Cache embeddings; reuse results; keep the judge model small |
| Semantic chunking is slow or costly | Optional iteration 4 only; skip if time or credits are short |
| Thresholds tuned on the same queries we report on | 15 tuning / 5 held-out split (§6) |
| Synthetic data makes results look too easy | Include vocabulary-mismatch, multi-doc and unanswerable queries; write gold labels before running |
| LLM-judge bias | Hand-check a subset; report agreement |
| Reviewers grade against sample deliverables | Keep a clearly named 20-query evaluation report with resolution metrics |
| Instructor ShopEasy overlap | Different company, different documents, and added reranking, escalation, evaluation and LangGraph |
