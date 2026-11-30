"""Ask the bot a question from the command line (the final configuration).

    uv run python -m supportsage.ask "How long is the password reset link valid?"
    uv run python -m supportsage.ask --mode dense --no-gate "What does error BIL-3021 mean?"

Needs the index built first:  uv run python -m supportsage.indexing
"""

from __future__ import annotations

import argparse

from supportsage.graph import FINAL_CONFIG, BotResponse, build_bot, make_config


def format_response(r: BotResponse) -> str:
    lines = [f"Question : {r.question}", f"Route    : {r.route.upper()}  (mode={r.mode})"]
    if r.reason:
        lines.append(f"Reason   : {r.reason}")
    lines.append(f"Answer   : {r.answer}")
    if r.citations:
        lines.append("Citations: " + ", ".join(r.citations))
    if r.confidence is not None:
        lines.append(f"Model confidence: {r.confidence:.2f}")
    lines.append("Sources  :")
    for s in r.sources:
        score = s["rerank_score"] if s["rerank_score"] is not None else s["dense_score"]
        label = "rerank" if s["rerank_score"] is not None else "similarity"
        lines.append(f"  - {s['chunk_id']:<12} {label}={score:.2f}  {s['title']}")
    t = r.timings
    lines.append(f"Time     : {t['total_ms'] / 1000:.1f}s total ({t.get('retrieval_ms', 0) / 1000:.1f}s retrieval, {t.get('generate_ms', 0) / 1000:.1f}s generation)")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Ask SupportSage a question")
    ap.add_argument("question")
    ap.add_argument("--mode", choices=["dense", "hybrid", "hybrid_rerank"], default=FINAL_CONFIG.mode)
    ap.add_argument("--no-gate", action="store_true", help="never escalate (iterations 0-2 behaviour)")
    args = ap.parse_args()
    cfg = make_config(args.mode, gate=not args.no_gate)
    print(format_response(build_bot(cfg).ask(args.question)))


if __name__ == "__main__":
    main()
