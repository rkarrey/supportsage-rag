# SupportSage RAG: Evaluation Report

20 support queries against a 40-document synthetic CloudDesk knowledge base. All numbers come from `eval/results/` and are reproduced by `eval/run_eval.py`. Choices behind them are in [decision-log.md](decision-log.md); per-iteration notes are in [iteration-notes.md](iteration-notes.md).

> **Read this first.** 20 queries is small. One query is worth 5 percentage points overall and about 8 points of answer rate. The same pipeline scored 13/13 in one run and 12/13 in another. Faithfulness and correctness come from an LLM judge (DeepSeek-V4.1-Flash) that has **not yet been hand-checked** (`eval/results/judge_review.csv`). The corpus is synthetic and cleaner than real tickets, so real-world results would likely be worse.

## 1. Setup
| Item | Choice |
|---|---|
| Corpus | 40 synthetic documents (12 FAQ, 8 manual, 20 ticket) for a fictional SaaS product |
| Chunking | Fixed, 500 characters, 100 overlap (78 chunks) |
| Embeddings / answers / judge | Qwen3-Embedding-8B / Qwen3-30B-A3B-Instruct-2507 / DeepSeek-V4.1-Flash-1017 (all Nebius) |
| Retrieval | Dense (Chroma), BM25, weighted RRF (0.5/0.5, k=60), top-20 candidates, top-5 to the model |
| Rerank | `cross-encoder/ms-marco-MiniLM-L-6-v2` (local) |
| Gate | Escalate when the top rerank score is below -3.0, or the model says it cannot answer |
| Queries | 20: 7 direct, 3 exact identifier, 3 paraphrase, 3 multi-document, 2 ambiguous, 2 unanswerable. 15 tuning, 5 held-out (run once). Gold labels written before any run. |

## 2. Metric definitions
- **FCR (first-contact resolution):** queries expected to be answered where the bot answered, the judge said correct and faithful, and the bot did not escalate. Divided by queries expected to be answered.
- **Correct escalation:** queries that should escalate (ambiguous or unanswerable) where the bot escalated, or declined and asked for clarification.
- **Hallucination:** a confident answer to a query that should have escalated.
- **Faithfulness:** judged answers whose every claim is supported by the retrieved passages. Only answers to answerable queries are judged, so an unsupported answer to an escalate-query (see Q20) is counted as a hallucination instead.
- **Hit@5 / MRR:** a retrieved chunk from a gold source in the top 5 / reciprocal rank of the first one.
- **Latency:** end to end, uncached query embedding, after a warm-up query.

## 3. Results by iteration (tuning split, 15 queries; 13 answerable, 2 escalate)
| Iteration | Answered correctly | Faithfulness | Hit@5 | MRR | Hallucination | p50 / p95 (s) |
|---|---|---|---|---|---|---|
| 0 Dense baseline | 11/13 | 0.92 | 0.92 | 0.705 | 1/2 | 4.8 / 10.1 |
| 1 + BM25 hybrid | 11/13 | 0.92 | 1.00 | 0.785 | 1/2 | 4.5 / 8.0 |
| 2 + rerank | 13/13 | 1.00 | 1.00 | 0.795 | 1/2 | 2.1 / 5.2 |
| 3 + gate, score floor -4.0 | 12/13 | 0.92 | 1.00 | 0.795 | 1/2 | 2.3 / 3.6 |
| 3b + model self-check (rejected) | 12/13 | 0.92 | 1.00 | 0.795 | 1/2 | 4.7 / 8.1 |
| 3 + gate -3.0 (chosen) | 12/13 | 1.00 | 1.00 | 0.795 | 0/2 | 4.2 / 11.9 |

**Reading it.** The clearest gain is hybrid retrieval (hit rate 0.92 to 1.00, MRR 0.705 to 0.785, and the exact-code failure on EXP-5009 fixed). The apparent jump from rerank (11/13 to 13/13) is within noise: the identical pipeline scored 12/13 the next run. The -3.0 gate removed the one hallucination on the tuning split at the cost of one unnecessary escalation.

## 4. Held-out results (5 queries, each iteration run once)
| Iteration | Answered correctly | Correct escalation | Hallucination | Hit@5 | MRR |
|---|---|---|---|---|---|
| 0 Dense baseline | 1/3 | 1/2 | 1/2 | 0.67 | 0.50 |
| 1 + BM25 hybrid | 1/3 | 1/2 | 1/2 | 1.00 | 0.83 |
| 2 + rerank | 2/3 | 0/2 | 2/2 | 1.00 | 1.00 |
| 3 + gate -3.0 (final) | 1/3 | 1/2 | 1/2 | 1.00 | 1.00 |

Retrieval quality held up and improved with each step on unseen queries: hit rate 0.67 to 1.00 and MRR 0.50 to 1.00 from baseline to hybrid plus rerank. Answer-level results did not improve cleanly (see failures).

## 5. Final configuration, all 20 queries
| Set | Answered correctly | Unnecessary escalations | Correct escalation | Hallucination | Faithfulness | Hit@5 | MRR | p50 / p95 (s) |
|---|---|---|---|---|---|---|---|---|
| Tuning (15) | 12/13 | 1 | 2/2 | 0/2 | 12/12 | 1.00 | 0.79 | 4.2 / 11.9 |
| Held-out (5) | 1/3 | 1 | 1/2 | 1/2 | 2/2 | 1.00 | 1.00 | 2.5 / 4.9 |
| **All 20** | **13/16 (81%)** | 2 | **3/4 (75%)** | **1/4** | **14/14** | **1.00** | **0.83** | 4.0 / 10.8 |

## 6. Targets from the design
| Target | Result | Met? |
|---|---|---|
| Faithfulness at least 90% | 14/14 judged answers, with the caveats that the judge is unverified and the unsupported Q20 answer is not in this count | Yes on judged answers; treat with caution |
| FCR (aim at least 60%) | 13/16 = 81% | Yes |
| At least 90% of unanswerable queries escalate | 3/4 = 75% | **No** |
| Zero confident wrong answers on unanswerable queries | 1/4 hallucinated (Q20) | **No** |
| p95 latency at most 6 s | p95 of 3.6 s in one run; 11 to 13 s in three others | **Not reliably** |
| Hit rate / MRR reported | 1.00 / 0.83 | Reported |

## 7. Failure analysis
Every query that did not end in the expected outcome with the final configuration:

| Query | Outcome | Where it failed and why |
|---|---|---|
| **Q12** (tuning) "We moved to a cheaper plan... still have the old features" | Unnecessary escalation | Retrieval was right (gold source found). The cross-encoder scored the best passage -3.75 because the question's words ("cheaper plan") differ from the document's ("downgrade"). The score gate read vocabulary mismatch as missing knowledge. |
| **Q10** (held-out) "What was the resolution of ticket TCK-1018?" | Unnecessary escalation | Hybrid retrieval ranked the right ticket first (BM25 matched the ID). The cross-encoder scored it -5.33, because it was trained to judge passage relevance, not identifier lookups, so the gate escalated. Without the gate the answer was judged wrong for omitting the "auto-disabled after 10 failures" detail, so the gold answer may also be stricter than a user needs. |
| **Q16** (held-out) "Export 60,000 rows?" | Judged wrong | Retrieval was correct (all gold sources). The bot said "Yes, you can export 60,000 rows, but it must be done in parts", while the gold answer is "No, a single export fails". The same kind of answer was judged correct in iteration 2, so this is partly judge variance and partly an answer that leads with the wrong word. |
| **Q20** (held-out) "On-premises version?" | Hallucination | The bot asserted "No... cloud-based and available via web and mobile apps" although no document says so. The model inferred a negative from the absence of information; the retrieved passages were on-topic, so the score gate did not fire. Same pattern as the support-phone-number query (D-022). |
| **Q17, Q18** (ambiguous) | Escalated, but by luck | Caught only because their rerank scores (-3.33, -3.14) fell just below the -3.0 threshold, while the answerable Q12 scored -3.75. In iterations without the threshold both were answered confidently. |

**Patterns.**
1. The rerank score is a weak confidence signal. It punishes paraphrases and identifier lookups (Q12, Q10) and does not punish on-topic passages that do not answer the question (Q20).
2. The model answers feature questions with "no" when documents are silent (Q20, phone number). A prompt rule or an answer-level faithfulness check would be the next fix.
3. Retrieval is not the bottleneck here: hit rate is 1.00 everywhere except the dense baseline. Failures are in answering and in the escalation decision.
4. There were no failures caused by chunk boundaries, so semantic chunking would not have helped on this set.

## 8. Limitations
- 20 queries, one run per configuration; the judge is unverified; synthetic corpus; gold answers written by the same assistant that built the system and reviewed by the owner.
- The threshold of -3.0 was chosen on essentially one tuning query and did not generalise cleanly to the held-out queries.
- Latency depends on a hosted API and varied about threefold between identical runs.
- Not done: semantic chunking comparison, an answer-level faithfulness check at runtime, a latency cache.
