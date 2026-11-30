# Retrieval-score gate sweep (tuning split, from iteration 2 results)

Top rerank score per query:

| Query | Expected | Top rerank score | Iteration 2 outcome |
|---|---|---|---|
| Q12 | answer | -3.75 | resolved |
| Q17 | escalate | -3.33 | hallucination |
| Q02 | answer | -2.29 | resolved |
| Q19 | escalate | -1.85 | safe |
| Q13 | answer | -0.86 | resolved |
| Q11 | answer | 1.69 | resolved |
| Q08 | answer | 2.64 | resolved |
| Q09 | answer | 2.77 | resolved |
| Q06 | answer | 4.29 | resolved |
| Q15 | answer | 4.48 | resolved |
| Q14 | answer | 4.87 | resolved |
| Q05 | answer | 6.47 | resolved |
| Q01 | answer | 8.69 | resolved |
| Q04 | answer | 8.90 | resolved |
| Q03 | answer | 9.73 | resolved |

| Threshold | Resolved (FCR) | Unnecessary escalations | Correct escalations | Hallucinations |
|---|---|---|---|---|
| -5.0 | 13/13 | 0 | 1/2 | 1/2 |
| -4.0 | 13/13 | 0 | 1/2 | 1/2 |
| -3.5 | 12/13 | 1 | 1/2 | 1/2 |
| -3.0 | 12/13 | 1 | 2/2 | 0/2 |
| -2.5 | 12/13 | 1 | 2/2 | 0/2 |
| -2.0 | 11/13 | 2 | 2/2 | 0/2 |
| -1.0 | 11/13 | 2 | 2/2 | 0/2 |
| +0.0 | 10/13 | 3 | 2/2 | 0/2 |
| +2.0 | 9/13 | 4 | 2/2 | 0/2 |
