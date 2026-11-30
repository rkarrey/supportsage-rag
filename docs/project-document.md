# SupportSage RAG: Customer Support Knowledge Base with Hybrid Search and Escalation

Week 2 project, The Gen Academy. Use case: Project 4 (Customer Support Knowledge Base with Hybrid Search). Track: code, LangChain and LangGraph.

- GitHub repository: [ADD LINK]
- Demo video (5 minutes or less): [ADD LINK]
- Date: November 2026

---

## 1. Project overview

**One-liner.** My RAG app helps support agents and customers answer how-to, troubleshooting and policy questions from a 40-document CloudDesk support knowledge base (FAQs, manuals, resolved tickets) in a chat interface, with at least 90% faithfulness, a p95 latency of 6 seconds or less, and escalation to a human whenever confidence is low.

**What it does.** A question goes through hybrid retrieval (semantic search plus keyword search), a reranker, and a confidence gate. If the gate is satisfied, the model writes a short answer that cites its sources. If not, the bot hands the question to a human agent and says why instead of guessing.

**Framework fields**

| Field | What I did |
|---|---|
| Use case | A support agent or customer asks a product question and gets a cited answer or an escalation. |
| Corpus | Fictional SaaS product "CloudDesk": 12 FAQs, 8 manuals, 20 resolved tickets, English, Markdown with metadata. Owner: a fictional support-ops team. |
| Ingestion and cleaning | Loader reads each file's metadata, strips markup tags, decodes HTML entities, removes ticket signatures and confidentiality footers, normalises whitespace, and adds a title heading where missing. |
| Ingestion and freshness | A content hash per file is stored in a manifest, so a re-run reports new, changed, unchanged and removed documents and only changed text is re-embedded. Stated cadence: weekly re-index plus a manual run on change. |
| Chunking and embedding | Fixed-size recursive chunks (500 characters, 100 overlap), giving 78 chunks. Embeddings: Qwen3-Embedding-8B on Nebius, cached on disk. |
| Retrieval | Chroma (dense, cosine) and BM25 (keyword), fused by weighted Reciprocal Rank Fusion, top 20 candidates, reranked by a local cross-encoder to the top 5. |

**Architecture**

```
docs -> clean -> chunk -> embed -> Chroma ---+
                       \-> BM25 index -------+-> RRF fusion -> cross-encoder rerank
                                                                   |
                                          retrieval gate (score < -3.0?) -> escalate
                                                                   |
                                              generate answer + citations
                                                                   |
                                  answer gate (model cannot answer?) -> escalate
                                                                   |
                                                                answer
```

LangGraph runs this as a state graph with nodes for retrieve, retrieval gate, generate, answer gate and escalate.

**Technology**

| Purpose | Tool |
|---|---|
| Orchestration | LangChain, LangGraph |
| Answer model, embeddings, judge | Nebius Token Factory (OpenAI-compatible API): Qwen3-30B-A3B-Instruct-2507, Qwen3-Embedding-8B, DeepSeek-V4.1-Flash-1017 |
| Vector store | Chroma (local) |
| Keyword search | rank_bm25 |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` via sentence-transformers (local) |
| Chat UI (bonus) | Streamlit |
| Environment | Python 3.12, uv, pytest (69 tests) |

---

## 2. Dataset

The corpus is synthetic, written for this project, and deliberately different from the instructor's ShopEasy data. It was drafted with Claude Code from a design I specified, and I reviewed it. Every document has front-matter metadata (`source_id`, `title`, `doc_type`, `product_area`, `updated_at`, `owner`).

| Type | Count | Length |
|---|---|---|
| FAQ | 12 | 58 to 90 words |
| Product manual | 8 | 175 to 245 words |
| Resolved ticket | 20 | 53 to 101 words |

Product areas: accounts and billing, integrations, notifications, permissions, exports and data, security, performance.

**Conditions built in for evaluation:**
- **Noise to clean:** every ticket has a signature and confidentiality footer; some contain `<br>` tags and HTML entities.
- **Exact identifiers:** error codes such as BIL-3021, INT-4401, INT-4429, EXP-5003 and EXP-5009.
- **Vocabulary mismatch:** documents say "guest", "downgrade", "Trash"; users say "client", "cheaper plan", "recycle bin".
- **Multi-document answers:** for example guest rights plus guest limits.
- **Conflicting source:** an older ticket (TCK-1011, 2025) says exports are limited to 10,000 rows; the current limit is 50,000.
- **Topics deliberately missing:** Jira import and on-premises hosting.

Limitation: synthetic text is cleaner and more uniform than real tickets, so results would probably be worse on real data. Full details: `docs/data-dictionary.md`.

**Evaluation queries.** 20 support-style queries with gold labels written before any run: 7 direct, 3 exact identifier, 3 paraphrase, 3 multi-document, 2 ambiguous, 2 unanswerable. Claude Code drafted them from the corpus facts and I reviewed and approved them. 15 were used for tuning and 5 were held out and run once at the end.

---

**Chat UI (bonus).** A Streamlit app (`app/streamlit_app.py`) puts a chat front end on the same pipeline. It shows the answer with its citations, an escalation banner with the reason when the bot hands over, the time taken, and the retrieved sources behind each answer. The sidebar lets you switch between the dense, hybrid and hybrid-plus-rerank modes, turn the gate on or off, and change its threshold, which makes the iteration results easy to demonstrate live.

---

## 3. Prompts and agent instructions

All prompts are in `src/supportsage/prompts.py`.

**Answer prompt (system message)**

```
You are SupportSage, a customer support assistant for CloudDesk, a project management product.

Answer the customer's question using ONLY the numbered context passages provided. Do not use outside knowledge, and do not guess.

Rules:
1. Cite the source id of every passage you rely on, in square brackets inside the answer, for example [FAQ-004] or [TCK-1010]. List the same ids in `citations`.
2. If the passages do not contain the answer, set `can_answer` to false, say briefly that you could not find it in the knowledge base, and do not invent details.
3. If passages disagree, prefer the one with the most recent updated date and say the older value is outdated.
4. If the question is too vague to answer, set `can_answer` to false and ask one short clarifying question.
5. Keep the answer under 120 words, in plain language.

Set `confidence` between 0 and 1 for how well the passages support your answer.
```

Each retrieved passage is passed to the model with its source id, document type and last-updated date. The model returns a structured answer (`answer`, `citations`, `can_answer`, `confidence`). Citations that are not among the retrieved sources are dropped and recorded.

**Escalation message shown to the customer**

```
I could not find a reliable answer to this in the CloudDesk knowledge base, so I am passing your question to a human support agent. You will hear back by email at your account address.
```

**Judge prompt (grading faithfulness and correctness, DeepSeek model)**

```
You grade a customer-support bot's answer. You are given the customer question, a gold answer written by the project owner, the retrieved passages the bot saw, and the bot's answer.

Return two verdicts:
- faithful: true only if EVERY factual claim in the bot's answer is supported by the retrieved passages. Claims that go beyond the passages (even if plausible or true) make it false.
- correct: true only if the bot's answer agrees with the gold answer in substance (key facts, numbers and conditions). Extra harmless detail is fine; a missing or wrong key fact makes it false.

Be strict and literal. Give a one-sentence reason.
```

**Experimental self-check addendum (tried, not adopted)**

```
Self-check (answer these two extra fields honestly after drafting the answer):
- `fully_supported`: re-read your answer sentence by sentence. Set it to false if ANY statement, number or condition is not stated in the passages, including statements that merely sound plausible or fill a gap.
- `question_specific`: set it to false if the question leaves out something needed to answer it, such as which plan, which feature, or what exactly is failing. In that case do not choose a guess; set `can_answer` to false and ask a short clarifying question.
```

---

## 4. How I built it, and how I used AI coding tools

I built this with Claude Code in the Claude desktop app, working stage by stage: setup, corpus, ingestion, chunking and indexing, retrieval, the LangGraph flow, then evaluation. Claude Code wrote the code, tests and first drafts of the corpus, queries and documentation; I made the decisions, reviewed the drafts, approved the evaluation queries, and ran the project. Where it made a difference, I recorded the options considered, the evidence, who proposed it and why I chose it in a decision log (`docs/decision-log.md`, 28 entries).

Examples of decisions I made:
- Choosing Project 4 over my own "Enterprise Knowledge Base" idea, because Project 4 has hybrid retrieval and escalation built in and a clear evaluation set.
- Building a baseline first and improving one layer at a time, rather than comparing every option for every layer. Project 4 does not require comparisons for chunking or embedding.
- Staying on Nebius rather than switching to OpenAI like the instructor, to avoid extra spend.
- Replacing a "support phone number" evaluation query with a Jira question after its label proved ambiguous in a smoke test, rather than changing the corpus.
- Freezing the escalation threshold at -3.0 (preferring a human handoff to a confident wrong answer) before the held-out run, and not re-tuning afterwards.
- Rejecting the model self-check experiment because it did not help and was slower.

Working practices that made the AI assistance safer: tests for each stage (69 pass), a guard that refuses to run the evaluation until the queries are approved, a marker that blocks re-running the held-out set, keeping the API key only in a git-ignored `.env`, and writing gold labels before any run.

---

## 5. Iterations tried

Measured on the 15 tuning queries (13 answerable, 2 that should escalate). One query is worth about 8 points of answer rate, so small differences are noise.

| Iteration | Change | Answered correctly | Faithfulness | Hit@5 | MRR | Hallucination |
|---|---|---|---|---|---|---|
| 0 | Dense retrieval only | 11/13 | 0.92 | 0.92 | 0.705 | 1/2 |
| 1 | Add BM25 hybrid retrieval (RRF) | 11/13 | 0.92 | 1.00 | 0.785 | 1/2 |
| 2 | Add cross-encoder rerank | 13/13 | 1.00 | 1.00 | 0.795 | 1/2 |
| 3 | Add answer gate, score floor -4.0 | 12/13 | 0.92 | 1.00 | 0.795 | 1/2 |
| 3b | Add model self-check (rejected) | 12/13 | 0.92 | 1.00 | 0.795 | 1/2 |
| 3 (chosen) | Gate with score threshold -3.0 | 12/13 | 1.00 | 1.00 | 0.795 | 0/2 |

**What each step showed**
- **Baseline gaps:** dense search missed the exact error code EXP-5009 and answered about a different code; the vague question "How many users can we have?" was answered confidently with a claim the corpus does not make.
- **Hybrid:** fixed the exact-code failure; hit rate 0.92 to 1.00, MRR 0.705 to 0.785, multi-document coverage 0.75 to 1.00.
- **Rerank:** answer rate rose from 11/13 to 13/13, but the same pipeline then scored 12/13 on the next run, so I do not claim a proven gain.
- **Gate:** a sweep of the score threshold showed it cannot cleanly separate good answers from vague ones: the answerable Q12 scored -3.75 while the ambiguous Q17 scored -3.33.
- **Self-check:** the model reported its answer as supported and the question as specific every time, so it changed nothing, and it raised latency.
- **Not tuned:** fusion weights stayed at the default 0.5/0.5 because hit rate was already 1.00.
- **Not done:** the semantic chunking comparison; no failure was caused by chunk boundaries.

---

## 6. Evaluation results

Full report: `docs/evaluation-report.md`. Tables: `eval/results/`.

**Final configuration (hybrid + rerank + gate at -3.0), all 20 queries**

| Measure | Result |
|---|---|
| Answerable queries answered correctly (FCR) | 13/16 (81%) |
| Correct escalations (ambiguous or unanswerable) | 3/4 (75%) |
| Confident wrong answers where it should have escalated | 1/4 |
| Faithfulness on judged answers | 14/14 |
| Hit@5 / MRR | 1.00 / 0.83 |
| p50 / p95 latency | 4.0 s / 10.8 s |

**Held-out set (5 queries, run once)**

| Iteration | Answered correctly | Correct escalation | Hit@5 | MRR |
|---|---|---|---|---|
| 0 Dense baseline | 1/3 | 1/2 | 0.67 | 0.50 |
| 1 + hybrid | 1/3 | 1/2 | 1.00 | 0.83 |
| 2 + rerank | 2/3 | 0/2 | 1.00 | 1.00 |
| 3 + gate (final) | 1/3 | 1/2 | 1.00 | 1.00 |

**Targets**

| Target | Result | Met? |
|---|---|---|
| Faithfulness at least 90% | 14/14 judged answers (judge not yet fully verified, and the Q20 answer below is outside this count) | Yes, with caveats |
| FCR (aim 60%) | 81% | Yes |
| At least 90% of unanswerable queries escalate | 75% | No |
| No confident wrong answers on unanswerable queries | 1 of 4 | No |
| p95 latency at most 6 s | 3.6 s in one run, 11 to 13 s in three others | Not reliably |

**Judge check.** I hand-checked [FILL IN: number] of the judge's verdicts. Agreement on faithfulness: [FILL IN], on correctness: [FILL IN]. (Run `uv run python eval/make_judge_review.py --score` after filling in `eval/results/judge_review.csv`.)

**Failure analysis (final configuration)**
- **Q12, "We moved to a cheaper plan... still have the old features":** escalated unnecessarily. Retrieval was right, but the cross-encoder scored the best passage low because the question says "cheaper plan" and the document says "downgrade".
- **Q10, "What was the resolution of ticket TCK-1018?":** escalated unnecessarily. BM25 ranked the right ticket first, but the cross-encoder scored it -5.33 because it judges passage relevance, not identifier lookups.
- **Q16, "Export 60,000 rows?":** judged wrong. The bot answered "Yes, you can export 60,000 rows, but it must be done in parts" while the gold answer is that a single export fails. The same kind of answer was judged correct in another run, so this is partly judge variance.
- **Q20, "Do you offer an on-premises version?":** hallucination. The bot said "No... cloud-based and available via web and mobile apps" although no document says that. It inferred a negative from silence. The passages were on-topic, so the score gate did not fire.
- **Q17 and Q18 (ambiguous):** escalated, but only because their scores (-3.33, -3.14) fell just under the -3.0 threshold, so this is fragile.

---

## 7. Learnings and observations

1. **Retrieval was not the bottleneck.** Hit rate was 1.00 in every configuration except the dense baseline. Hybrid search helped, mainly for exact identifiers. The remaining failures were in answering and in deciding when to escalate.
2. **The rerank score is a weak confidence signal.** It punishes paraphrases and ID lookups and does not punish on-topic passages that fail to answer the question. A score threshold therefore trades one kind of error for another.
3. **Models answer "no" when documents are silent.** Both the support-phone-number and on-premises questions produced a confident negative with no source. The next step would be a prompt rule against asserting that something does not exist, or an answer-level faithfulness check at runtime.
4. **Small evaluations are noisy.** Identical pipelines scored 13/13 and 12/13, and latency varied about threefold between runs. I report one-query differences as noise and keep a held-out set that I did not tune on.
5. **Unanswerable test cases need unambiguous labels.** My first "unanswerable" query turned out to be answerable by inference from a channel list, so I replaced it instead of editing the corpus.
6. **A different judge helps but does not remove doubt.** Using a different model from the answerer avoids self-grading, but the judge was strict and sometimes inconsistent, which is why hand-checking a sample matters.
7. **Hosted APIs dominate latency.** The reranker adds about 0.3 s; the spread came from the model and embedding calls.

**Limitations.** 20 queries and one run per configuration; a synthetic corpus; gold answers written by the same assistant that built the system and reviewed by me; a threshold chosen on essentially one tuning query that did not generalise cleanly.

**What I would do next.** Add a rule or check against unsupported negative answers; replace the score threshold with a calibrated confidence signal; cache query embeddings and consider a faster model to meet the latency target; test on real tickets; try semantic chunking only if boundary failures appear.

---

## 8. Repository and how to run it

```
docs/             design, decision log, evaluation report, iteration notes, data dictionary
data/raw/         40 synthetic documents
data/eval/        20 evaluation queries with gold labels
src/supportsage/  config, ingest, chunking, embeddings, indexing, retrieval, generation, graph, evaluation
eval/             runner and results
tests/            69 unit tests
app/              Streamlit chat UI (bonus)
```

```bash
uv sync --extra rerank --extra ui
cp .env.example .env              # add your Nebius key
uv run python -m supportsage.indexing
uv run streamlit run app/streamlit_app.py     # chat UI
uv run python eval/run_eval.py --split tuning --iterations it0_baseline,it1_hybrid,it2_rerank
```
