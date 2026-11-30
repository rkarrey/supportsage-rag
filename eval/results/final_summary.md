# Final configuration results (hybrid + rerank + gate at -3.0)

| Set | n | FCR | Unnecessary escalations | Correct escalation | Hallucination | Faithfulness (judged answers) | Hit@5 | MRR | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| Tuning (15 queries, gate -3.0) | 15 | 12/13 (0.92) | 1 | 2/2 | 0/2 | 12/12 | 1.00 | 0.79 | 4.2 | 11.9 |
| Held-out (5 queries, run once) | 5 | 1/3 (0.33) | 1 | 1/2 | 1/2 | 2/2 | 1.00 | 1.00 | 2.5 | 4.9 |
| All 20 queries | 20 | 13/16 (0.81) | 2 | 3/4 | 1/4 | 14/14 | 1.00 | 0.83 | 4.0 | 10.8 |

Held-out results for every iteration (each run once):

| Iteration | FCR | Correct escalation | Hallucination | Faithfulness | Hit@5 | MRR |
|---|---|---|---|---|---|---|
| it0_baseline | 1/3 | 1/2 | 1/2 | 1/2 | 0.67 | 0.50 |
| it1_hybrid | 1/3 | 1/2 | 1/2 | 2/3 | 1.00 | 0.83 |
| it2_rerank | 2/3 | 0/2 | 2/2 | 3/3 | 1.00 | 1.00 |
| it3_gate | 1/3 | 1/2 | 1/2 | 2/2 | 1.00 | 1.00 |
