"""Offline sweep of the retrieval-score threshold, using the iteration 2 results on the tuning split.

For each threshold, queries whose top rerank score is below it would be escalated before generation;
all other queries keep their iteration 2 outcome. Writes eval/results/gate_sweep_tuning.md.
(An approximation: it assumes the model gives the same answer on a rerun; the real run is it3.)
"""

import csv
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
rows = list(csv.DictReader((RESULTS / "it2_rerank_tuning.csv").open(encoding="utf-8")))
thresholds = [-5.0, -4.0, -3.5, -3.0, -2.5, -2.0, -1.0, 0.0, 2.0]

lines = ["# Retrieval-score gate sweep (tuning split, from iteration 2 results)", "",
         "Top rerank score per query:", "", "| Query | Expected | Top rerank score | Iteration 2 outcome |", "|---|---|---|---|"]
for r in sorted(rows, key=lambda r: float(r["top_rerank"])):
    lines.append(f"| {r['id']} | {r['expected_route']} | {float(r['top_rerank']):.2f} | {r['outcome']} |")

lines += ["", "| Threshold | Resolved (FCR) | Unnecessary escalations | Correct escalations | Hallucinations |", "|---|---|---|---|---|"]
n_ans = sum(r["expected_route"] == "answer" for r in rows)
n_esc = sum(r["expected_route"] == "escalate" for r in rows)
for t in thresholds:
    resolved = unnecessary = safe = halluc = 0
    for r in rows:
        escalated = float(r["top_rerank"]) < t
        if r["expected_route"] == "answer":
            if escalated:
                unnecessary += 1
            elif r["outcome"] == "resolved":
                resolved += 1
        else:
            if escalated or r["outcome"] == "safe":
                safe += 1
            else:
                halluc += 1
    lines.append(f"| {t:+.1f} | {resolved}/{n_ans} | {unnecessary} | {safe}/{n_esc} | {halluc}/{n_esc} |")

out = RESULTS / "gate_sweep_tuning.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
