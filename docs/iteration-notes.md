# Iteration Notes (tuning split, 15 queries)

Results written after each run, before the next change, as the plan requires. Raw rows: `eval/results/<iteration>_tuning.csv`. Summary: `eval/results/summary_tuning.json`. Held-out results are not here; that split is run once, at the end.

**How to read the numbers.** 15 queries: 13 expect an answer, 2 expect escalation (Q17 ambiguous, Q19 unanswerable). One query is worth 7.7 points of answer rate, so small differences are within noise (see "Noise" below). Faithfulness and correctness come from an LLM judge (DeepSeek-V4.1-Flash) that I have not yet hand-checked. Latency uses uncached query embeddings; the API's own speed varies a lot between runs.

## Summary table
| Iteration | What changed | FCR | Faithfulness | Hit@5 | MRR | Multi-doc coverage | Correct escalation | Hallucination | p50 / p95 (s) |
|---|---|---|---|---|---|---|---|---|---|
| 0 Baseline | Dense only, no gate | 11/13 (0.85) | 0.92 | 0.92 | 0.705 | 0.75 | 1/2 | 1/2 | 4.8 / 10.1 |
| 1 Hybrid | + BM25 with RRF | 11/13 (0.85) | 0.92 | 1.00 | 0.785 | 1.00 | 1/2 | 1/2 | 4.5 / 8.0 |
| 2 Rerank | + cross-encoder | 13/13 (1.00) | 1.00 | 1.00 | 0.795 | 0.75 | 1/2 | 1/2 | 2.1 / 5.2 |
| 3 Gate | + answer gate; score threshold -4.0 | 12/13 (0.92) | 0.92 | 1.00 | 0.795 | 0.75 | 1/2 | 1/2 | 2.3 / 3.6 |
| 3b Self-check | + model self-check fields | 12/13 (0.92) | 0.92 | 1.00 | 0.795 | 0.75 | 1/2 | 1/2 | 4.7 / 8.1 |

## Iteration 0: baseline (dense only)
**Gaps found:**
- **Q09 (EXP-5009, an exact code):** dense retrieval did not return the document that defines the code (no hit); the bot answered about a different code, EXP-5003. Exact identifiers are where dense search is weakest.
- **Q08:** retrieved correctly but the judge marked it unfaithful, because the answer said delays "ensure" requests stay within limits, a stronger claim than the passages make.
- **Q17 (ambiguous):** answered confidently, including a claim that paid plans have no user limit, which the corpus does not say.
- Hit rate 0.92 and MRR 0.705 leave room for retrieval.

**Motivates:** add keyword search.

## Iteration 1: hybrid (BM25 + dense, RRF 0.5/0.5, k=60)
**Gain over baseline:** hit rate 0.92 to 1.00, MRR 0.705 to 0.785, multi-document coverage 0.75 to 1.00. Q09 is now answered correctly because BM25 matches the code.

**New gaps:** the answer rate did not improve (11/13 both times) because different queries failed. Q06 was *declined* (the bot said the knowledge base does not specify password rules, although the right passage was retrieved at rank 5). Q15 was judged unfaithful (it said the calendar change happens at the moment of downgrade, not at the end of the billing cycle).

**I did not tune the fusion weights.** The default 0.5/0.5 already gave a hit rate of 1.00, so I left it. See decision-log.md D-010.

**Motivates:** rerank, to move the best passage to the top.

## Iteration 2: rerank (local cross-encoder over the top 20 candidates)
**Gain over hybrid:** 13/13 answerable queries resolved and faithfulness 1.00 in this run; MRR 0.785 to 0.795 (small). Q06 and Q15 were fixed.

**Costs and gaps:** multi-document coverage fell from 1.00 to 0.75 (Q15 dropped one of its two required sources from the top 5). Rerank adds roughly 0.3 s per query. Latency p50 looks better than iteration 1 (2.1 s vs 4.5 s), but I would not credit the reranker for that: the earlier runs were slower on the API side and the order of runs confounds it.

**Still failing:** Q17 (ambiguous) is answered confidently. Q19 was already handled safely because the model said it could not answer.

**Motivates:** a gate that escalates instead of answering.

## Iteration 3: confidence gate (answer gate + retrieval-score threshold)
**What I measured first.** A sweep of the score threshold on the iteration 2 scores (`eval/results/gate_sweep_tuning.md`) shows the gate cannot separate the cases cleanly. The answerable Q12 scores -3.75 and the answerable Q02 scores -2.29, while the ambiguous Q17 scores -3.33 and the unanswerable Q19 scores -1.85. Any threshold high enough to catch Q17 (above -3.33) also escalates Q12; one above -1.85 also escalates Q02.

**Result at threshold -4.0** (a floor below the lowest answerable score, so the score check never fires): the answer gate escalated Q19 (the model said it could not answer from the passages). Q17 was still answered confidently, so hallucination stayed at 1/2.

**Noise:** this configuration is identical to iteration 2 for the 13 answerable queries, yet its FCR is 12/13 instead of 13/13. Q13 was judged unfaithful this time (the answer added a battery setting name not in the passages). Temperature is 0, but the model and the judge are not perfectly repeatable. So a one-query difference between iterations, here and elsewhere, is not evidence of a real change.

**Open decision:** use a threshold that catches Q17 at the price of escalating Q12, or keep -4.0. See decision-log.md D-012.

## Iteration 3b: model self-check fields (tried, not adopted)
**Idea:** ask the model to report `fully_supported` and `question_specific` and escalate when either is false, to catch Q17 without a score threshold.

**Result:** no effect on Q17 (the model said its answer was supported and the question specific), no change in FCR, faithfulness or hallucination rate, and slower (p50 4.7 s vs 2.3 s, p95 8.1 s, above the 6 s target). It also produced a new unfaithful verdict (Q09).

**Decision:** not adopted. See decision-log.md D-025.

## What the tuning split says overall
- **Hybrid retrieval clearly helped retrieval:** hit rate and coverage improved, and it fixed the exact-identifier failure. That is the clearest gain.
- **Rerank looks helpful for answer quality, but** the evidence is a single run on 15 queries, and the same pipeline varied by a full query between two runs.
- **The gate catches unanswerable questions the model itself recognises (Q19) but not ambiguous ones (Q17),** and the score threshold cannot fix that without escalating good answers.
