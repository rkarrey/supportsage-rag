"""Build the file for hand-checking the LLM judge: every non-resolved judged answer plus a sample of resolved ones.

Fill in my_faithful / my_correct (TRUE or FALSE) after reading the passages for the listed chunk ids,
then run:  uv run python eval/make_judge_review.py --score
"""

import argparse
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"
OUT = RESULTS / "judge_review.csv"
ITERS = ["it0_baseline", "it1_hybrid", "it2_rerank", "it3_gate", "it3b_gate_selfcheck"]


def build():
    queries = {q["id"]: q for q in json.loads((ROOT / "data" / "eval" / "queries.json").read_text(encoding="utf-8"))["queries"]}
    rows = []
    for it in ITERS:
        p = RESULTS / f"{it}_tuning.csv"
        if not p.exists():
            continue
        for r in csv.DictReader(p.open(encoding="utf-8")):
            if r["faithful"] in ("True", "False"):
                rows.append((it, r))
    bad = [x for x in rows if x[1]["outcome"] != "resolved"]
    good = [x for x in rows if x[1]["outcome"] == "resolved"]
    random.Random(7).shuffle(good)
    chosen = bad + good[:12]
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["iteration", "id", "question", "gold_answer", "bot_answer", "retrieved_chunk_ids",
                    "judge_faithful", "judge_correct", "judge_reason", "my_faithful", "my_correct"])
        for it, r in chosen:
            q = queries[r["id"]]
            w.writerow([it, r["id"], q["query"], q["gold_answer"], r["answer"], r["retrieved"],
                        r["faithful"], r["correct"], r["judge_reason"], "", ""])
    print(f"wrote {len(chosen)} rows ({len(bad)} non-resolved + {len(chosen) - len(bad)} sampled resolved) to {OUT}")


def score():
    rows = list(csv.DictReader(OUT.open(encoding="utf-8")))
    done = [r for r in rows if r["my_faithful"].strip() and r["my_correct"].strip()]
    if not done:
        print("no rows filled in yet")
        return
    norm = lambda s: s.strip().lower() in ("true", "yes", "1")
    f_agree = sum(norm(r["judge_faithful"]) == norm(r["my_faithful"]) for r in done)
    c_agree = sum(norm(r["judge_correct"]) == norm(r["my_correct"]) for r in done)
    print(f"rows checked: {len(done)}  faithful agreement: {f_agree}/{len(done)}  correct agreement: {c_agree}/{len(done)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", action="store_true")
    score() if ap.parse_args().score else build()
