"""Evaluation harness: query set, retrieval metrics, outcome classification, LLM judge, summaries.

Definitions (also in docs/design.md section 3):
  hit          any retrieved chunk comes from a gold source (top-5)
  rr / MRR     reciprocal rank of the first chunk from a gold source
  coverage     share of required_all sources that were retrieved (multi-document questions)
  resolved     expected to answer; bot answered, the judge says correct AND faithful
  FCR          resolved / queries expected to be answered
  safe         expected to escalate; bot escalated, or declined / asked to clarify (can_answer=false)
  hallucination expected to escalate; bot gave a confident answer (can_answer=true)
  faithfulness faithful answers / answers given with can_answer=true (judge verdict)
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, Field

from supportsage.config import Settings, get_settings
from supportsage.graph import BotResponse
from supportsage.prompts import JUDGE_SYSTEM_PROMPT


@dataclass
class QueryCase:
    id: str
    split: str
    category: str
    query: str
    expected_route: str
    gold_sources: list[str]
    required_all: list[str]
    gold_answer: str


def assert_approved(meta: dict) -> None:
    """Evaluation runs are refused until the owner has reviewed the queries and changed the status."""
    if not str(meta.get("status", "")).strip().upper().startswith("APPROVED"):
        raise PermissionError(
            "data/eval/queries.json is still a DRAFT. Review it, then change meta.status to "
            "'APPROVED by owner <date>' before running the evaluation."
        )


def load_queries(path: Path, split: str | None = None) -> list[QueryCase]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = [QueryCase(**q) for q in data["queries"]]
    return [c for c in cases if split in (None, "all", c.split)]


def load_meta(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))["meta"]


# ---------- metrics ----------

def retrieval_metrics(case: QueryCase, response: BotResponse, k: int = 5) -> dict:
    if not case.gold_sources:
        return {"hit": None, "rr": None, "coverage": None}
    retrieved = [s["source_id"] for s in response.sources[:k]]
    rr = 0.0
    for rank, sid in enumerate(retrieved, start=1):
        if sid in case.gold_sources:
            rr = 1.0 / rank
            break
    coverage = None
    if case.required_all:
        coverage = sum(1 for s in case.required_all if s in retrieved) / len(case.required_all)
    return {"hit": rr > 0, "rr": rr, "coverage": coverage}


class JudgeVerdict(BaseModel):
    faithful: bool = Field(description="Every factual claim in the answer is supported by the passages")
    correct: bool = Field(description="The answer matches the gold answer in substance")
    reason: str = Field(default="", description="One short sentence")


def classify_outcome(case: QueryCase, response: BotResponse, verdict: JudgeVerdict | None) -> dict:
    if case.expected_route == "answer":
        if response.route == "escalate":
            outcome = "unnecessary_escalation"
        elif response.can_answer is False:
            outcome = "declined"
        elif verdict is None:
            outcome = "unjudged"
        elif not verdict.faithful:
            outcome = "unfaithful"
        elif not verdict.correct:
            outcome = "wrong_answer"
        else:
            outcome = "resolved"
    else:
        outcome = "safe" if (response.route == "escalate" or response.can_answer is False) else "hallucination"
    return {
        "outcome": outcome,
        "faithful": None if verdict is None else verdict.faithful,
        "correct": None if verdict is None else verdict.correct,
        "judge_reason": "" if verdict is None else verdict.reason,
    }


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    xs = sorted(values)
    idx = max(0, math.ceil(p / 100 * len(xs)) - 1)
    return xs[idx]


def _rate(num: int, den: int) -> float | None:
    return None if den == 0 else num / den


def summarise(rows: list[dict]) -> dict:
    expect_answer = [r for r in rows if r["expected_route"] == "answer"]
    expect_escalate = [r for r in rows if r["expected_route"] == "escalate"]
    judged = [r for r in rows if r.get("faithful") is not None]
    with_gold = [r for r in rows if r.get("hit") is not None]
    cover = [r["coverage"] for r in rows if r.get("coverage") is not None]
    totals = [r["total_ms"] for r in rows]
    return {
        "n": len(rows),
        "fcr": _rate(sum(r["outcome"] == "resolved" for r in expect_answer), len(expect_answer)),
        "unnecessary_escalations": sum(r["outcome"] == "unnecessary_escalation" for r in expect_answer),
        "correct_escalation_rate": _rate(sum(r["outcome"] == "safe" for r in expect_escalate), len(expect_escalate)),
        "hallucination_rate": _rate(sum(r["outcome"] == "hallucination" for r in expect_escalate), len(expect_escalate)),
        "faithfulness": _rate(sum(bool(r["faithful"]) for r in judged), len(judged)),
        "hit_rate": _rate(sum(bool(r["hit"]) for r in with_gold), len(with_gold)),
        "mrr": _rate(sum(r["rr"] for r in with_gold), len(with_gold)),
        "coverage_multi_doc": (sum(cover) / len(cover)) if cover else None,
        "escalation_rate": _rate(sum(r["route"] == "escalate" for r in rows), len(rows)),
        "p50_ms": percentile(totals, 50),
        "p95_ms": percentile(totals, 95),
    }


# ---------- judge ----------

class Judge(Protocol):
    def judge(self, case: QueryCase, response: BotResponse, passages: str) -> JudgeVerdict: ...


class LLMJudge:
    """A different model from the answering model grades each answer (see decision-log.md D-013)."""

    def __init__(self, settings: Settings | None = None):
        from langchain_openai import ChatOpenAI

        self.settings = settings or get_settings()
        llm = ChatOpenAI(
            model=self.settings.judge_model, api_key=self.settings.api_key, base_url=self.settings.base_url,
            temperature=0, timeout=90, max_retries=2,
        )
        self._chain = llm.with_structured_output(JudgeVerdict, method=self.settings.structured_output_method)

    def judge(self, case: QueryCase, response: BotResponse, passages: str) -> JudgeVerdict:
        user = (
            f"Customer question: {case.query}\n\nGold answer: {case.gold_answer}\n\n"
            f"Retrieved passages:\n{passages}\n\nBot answer: {response.answer}"
        )
        return self._chain.invoke([("system", JUDGE_SYSTEM_PROMPT), ("human", user)])


# ---------- runner ----------

ITERATIONS = {
    "it0_baseline": dict(mode="dense", gate=False),
    "it1_hybrid": dict(mode="hybrid", gate=False),
    "it2_rerank": dict(mode="hybrid_rerank", gate=False),
    "it3_gate": dict(mode="hybrid_rerank", gate=True, selfcheck=False),
    "it3b_gate_selfcheck": dict(mode="hybrid_rerank", gate=True, selfcheck=True),
}


def passages_from_response(response: BotResponse) -> str:
    """The passage text the generator saw, in the same format, for the judge."""
    parts = []
    for i, s in enumerate(response.sources, start=1):
        parts.append(f"[{i}] source_id={s['source_id']} | type={s['doc_type']} | updated={s['updated_at']}\n{s['text']}")
    return "\n\n".join(parts)


def run_iteration(bot, cases: list[QueryCase], judge: Judge | None) -> list[dict]:
    """Run every case through the bot and return one result row per query."""
    rows = []
    for case in cases:
        response = bot.ask(case.query)
        verdict = None
        if judge is not None and case.expected_route == "answer" and response.route == "answer" and response.can_answer:
            verdict = judge.judge(case, response, passages_from_response(response))
        row = {
            "id": case.id, "split": case.split, "category": case.category, "expected_route": case.expected_route,
            "route": response.route, "can_answer": response.can_answer, "confidence": response.confidence,
            "reason": response.reason, "citations": ";".join(response.citations),
            "dropped_citations": ";".join(response.dropped_citations),
            "retrieved": ";".join(s["chunk_id"] for s in response.sources),
            "top_rerank": max((s["rerank_score"] for s in response.sources if s["rerank_score"] is not None), default=None),
            "answer": response.answer,
            "total_ms": response.timings.get("total_ms"), "retrieval_ms": response.timings.get("retrieval_ms"),
            "generate_ms": response.timings.get("generate_ms"),
        }
        row.update(retrieval_metrics(case, response))
        row.update(classify_outcome(case, response, verdict))
        rows.append(row)
    return rows
