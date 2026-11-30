"""Combine the final-configuration results (tuning at threshold -3.0 + held-out) into one table.

Writes eval/results/final_summary.md. Reads the CSVs produced by run_eval.py.
"""

import csv
import json
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from supportsage.evaluation import summarise  # noqa: E402

R = ROOT / "eval" / "results"


def load(path):
    rows = []
    for r in csv.DictReader(path.open(encoding="utf-8")):
        def f(x):
            return None if x in ("", "nan") else float(x)

        def b(x):
            return None if x in ("", "nan") else x == "True"
        r["faithful"] = b(r["faithful"])
        r["hit"] = b(r["hit"])
        r["rr"] = f(r["rr"])
        r["coverage"] = f(r["coverage"])
        r["total_ms"] = float(r["total_ms"])
        rows.append(r)
    return rows


tuning = load(R / "it3_gate_tuning_thr-3.0.csv")
held = load(R / "it3_gate_heldout.csv")
parts = {"Tuning (15 queries, gate -3.0)": tuning, "Held-out (5 queries, run once)": held, "All 20 queries": tuning + held}


def fmt(v, pct=False):
    if v is None:
        return "n/a"
    return f"{v:.2f}" if not pct else f"{v:.0%}"


lines = ["# Final configuration results (hybrid + rerank + gate at -3.0)", "",
         "| Set | n | FCR | Unnecessary escalations | Correct escalation | Hallucination | Faithfulness (judged answers) | Hit@5 | MRR | p50 (s) | p95 (s) |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
out = {}
for name, rows in parts.items():
    s = summarise(rows)
    out[name] = s
    n_ans = sum(r["expected_route"] == "answer" for r in rows)
    n_esc = sum(r["expected_route"] == "escalate" for r in rows)
    resolved = sum(r["outcome"] == "resolved" for r in rows)
    safe = sum(r["outcome"] == "safe" for r in rows)
    hall = sum(r["outcome"] == "hallucination" for r in rows)
    judged = [r for r in rows if r["faithful"] is not None]
    faithful = sum(bool(r["faithful"]) for r in judged)
    lines.append(
        f"| {name} | {s['n']} | {resolved}/{n_ans} ({fmt(s['fcr'])}) | {s['unnecessary_escalations']} | {safe}/{n_esc} | {hall}/{n_esc} | "
        f"{faithful}/{len(judged)} | {fmt(s['hit_rate'])} | {fmt(s['mrr'])} | {s['p50_ms']/1000:.1f} | {s['p95_ms']/1000:.1f} |"
    )
lines += ["", "Held-out results for every iteration (each run once):", "",
          "| Iteration | FCR | Correct escalation | Hallucination | Faithfulness | Hit@5 | MRR |", "|---|---|---|---|---|---|---|"]
for it in ["it0_baseline", "it1_hybrid", "it2_rerank", "it3_gate"]:
    rows = load(R / f"{it}_heldout.csv")
    s = summarise(rows)
    n_ans = sum(r["expected_route"] == "answer" for r in rows)
    n_esc = sum(r["expected_route"] == "escalate" for r in rows)
    judged = [r for r in rows if r["faithful"] is not None]
    lines.append(
        f"| {it} | {sum(r['outcome']=='resolved' for r in rows)}/{n_ans} | {sum(r['outcome']=='safe' for r in rows)}/{n_esc} | "
        f"{sum(r['outcome']=='hallucination' for r in rows)}/{n_esc} | {sum(bool(r['faithful']) for r in judged)}/{len(judged)} | "
        f"{fmt(s['hit_rate'])} | {fmt(s['mrr'])} |"
    )
(R / "final_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
(R / "final_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print("\n".join(lines))
