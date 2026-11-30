"""Run the evaluation.

Examples
  uv run python eval/run_eval.py --split tuning --iterations it0_baseline,it1_hybrid,it2_rerank
  uv run python eval/run_eval.py --split tuning --iterations it3_gate --gate-threshold -1.5
  uv run python eval/run_eval.py --split heldout --iterations it3_gate --gate-threshold -1.5 --final

Safeguards: refuses a DRAFT query file; the held-out split needs --final and is refused if it was already run.
Latency runs use uncached query embeddings so the numbers are not flattered by the cache.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supportsage.config import get_settings  # noqa: E402
from supportsage.embeddings import get_embeddings  # noqa: E402
from supportsage.evaluation import (  # noqa: E402
    ITERATIONS, LLMJudge, assert_approved, load_meta, load_queries, run_iteration, summarise,
)
from supportsage.graph import GraphConfig, build_bot  # noqa: E402

QUERIES = ROOT / "data" / "eval" / "queries.json"
RESULTS = ROOT / "eval" / "results"
HELDOUT_MARKER = RESULTS / "HELDOUT_RUN.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["tuning", "heldout", "all"], default="tuning")
    ap.add_argument("--iterations", default="it0_baseline,it1_hybrid,it2_rerank")
    ap.add_argument("--gate-threshold", type=float, default=0.0)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--final", action="store_true", help="required for the held-out split; it may only be run once")
    ap.add_argument("--tag", default="", help="suffix for output file names")
    args = ap.parse_args()

    assert_approved(load_meta(QUERIES))
    if args.split in ("heldout", "all"):
        if not args.final:
            print("The held-out split is run once, at the end. Re-run with --final when the configuration is frozen.")
            return 2
        if HELDOUT_MARKER.exists():
            print(f"Refusing: the held-out split was already run ({HELDOUT_MARKER.name}). It must not be tuned against.")
            return 2

    settings = get_settings()
    cases = load_queries(QUERIES, args.split)
    judge = None if args.no_judge else LLMJudge(settings)
    RESULTS.mkdir(parents=True, exist_ok=True)

    summaries = {}
    for name in [n.strip() for n in args.iterations.split(",")]:
        spec = ITERATIONS[name]
        cfg = GraphConfig(mode=spec["mode"], gate_enabled=spec["gate"], min_rerank_score=args.gate_threshold,
                          selfcheck=spec.get("selfcheck", False))
        embeddings = get_embeddings(settings, cache_queries=False)  # honest latency: no cached query vectors
        bot = build_bot(cfg, settings, embeddings=embeddings)
        bot.ask("How do I reset my password?")  # warm-up (model loading, connections); not scored
        print(f"\n== {name}  mode={spec['mode']} gate={spec['gate']} threshold={args.gate_threshold if spec['gate'] else '-'} split={args.split} n={len(cases)}")
        t = time.perf_counter()
        rows = run_iteration(bot, cases, judge)
        print(f"   done in {time.perf_counter() - t:.0f}s")

        suffix = f"_{args.tag}" if args.tag else ""
        out = RESULTS / f"{name}_{args.split}{suffix}.csv"
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        s = summarise(rows)
        s["config"] = {"mode": spec["mode"], "gate": spec["gate"], "gate_threshold": args.gate_threshold if spec["gate"] else None}
        summaries[name] = s
        print("   " + json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k != "config"}))

    suffix = f"_{args.tag}" if args.tag else ""
    summary_path = RESULTS / f"summary_{args.split}{suffix}.json"
    existing = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    existing.update(summaries)
    existing["_generated"] = datetime.now().isoformat(timespec="seconds")
    summary_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    if args.split in ("heldout", "all"):
        HELDOUT_MARKER.write_text(json.dumps({"run_at": datetime.now().isoformat(timespec="seconds"), "iterations": args.iterations,
                                              "gate_threshold": args.gate_threshold}, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
