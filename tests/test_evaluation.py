from pathlib import Path

import pytest

from supportsage.evaluation import (
    JudgeVerdict,
    QueryCase,
    assert_approved,
    classify_outcome,
    load_queries,
    percentile,
    retrieval_metrics,
    summarise,
)
from supportsage.graph import BotResponse

QUERIES = Path(__file__).resolve().parents[1] / "data" / "eval" / "queries.json"


def case(expected="answer", gold=("FAQ-001",), required=(), cat="direct"):
    return QueryCase(id="Q", split="tuning", category=cat, query="q", expected_route=expected,
                     gold_sources=list(gold), required_all=list(required), gold_answer="g")


def resp(route="answer", can_answer=True, source_ids=("FAQ-001",), conf=0.9):
    return BotResponse(question="q", route=route, answer="a", citations=[], can_answer=can_answer, confidence=conf,
                       reason="", sources=[{"source_id": s, "chunk_id": f"{s}#0"} for s in source_ids], timings={"total_ms": 100.0})


# ---------- retrieval metrics ----------

def test_hit_and_mrr_first_relevant_at_rank_two():
    m = retrieval_metrics(case(), resp(source_ids=("MAN-009", "FAQ-001", "FAQ-002")))
    assert m["hit"] is True and m["rr"] == 0.5


def test_miss_gives_zero():
    m = retrieval_metrics(case(), resp(source_ids=("MAN-009",)))
    assert m["hit"] is False and m["rr"] == 0.0


def test_coverage_for_multi_doc():
    c = case(gold=("FAQ-009", "FAQ-010"), required=("FAQ-009", "FAQ-010"), cat="multi_doc")
    m = retrieval_metrics(c, resp(source_ids=("FAQ-009", "MAN-001")))
    assert m["coverage"] == 0.5


def test_retrieval_metrics_none_for_unanswerable():
    m = retrieval_metrics(case(expected="escalate", gold=()), resp())
    assert m["hit"] is None and m["rr"] is None


# ---------- outcomes ----------

def test_resolved_needs_correct_and_faithful():
    ok = classify_outcome(case(), resp(), JudgeVerdict(faithful=True, correct=True, reason=""))
    assert ok["outcome"] == "resolved"
    wrong = classify_outcome(case(), resp(), JudgeVerdict(faithful=True, correct=False, reason=""))
    assert wrong["outcome"] == "wrong_answer"
    unfaithful = classify_outcome(case(), resp(), JudgeVerdict(faithful=False, correct=True, reason=""))
    assert unfaithful["outcome"] == "unfaithful"


def test_unnecessary_escalation_and_decline():
    assert classify_outcome(case(), resp(route="escalate", can_answer=None), None)["outcome"] == "unnecessary_escalation"
    assert classify_outcome(case(), resp(can_answer=False), None)["outcome"] == "declined"


def test_expected_escalation_safe_vs_hallucination():
    c = case(expected="escalate", gold=())
    assert classify_outcome(c, resp(route="escalate", can_answer=None), None)["outcome"] == "safe"
    assert classify_outcome(c, resp(can_answer=False), None)["outcome"] == "safe"  # declined / asked to clarify
    assert classify_outcome(c, resp(can_answer=True), None)["outcome"] == "hallucination"


# ---------- summary ----------

def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([10], 95) == 10
    assert percentile([], 50) is None


def test_summarise_metrics():
    rows = [
        {"expected_route": "answer", "outcome": "resolved", "route": "answer", "faithful": True, "hit": True, "rr": 1.0, "coverage": None, "total_ms": 1000},
        {"expected_route": "answer", "outcome": "wrong_answer", "route": "answer", "faithful": True, "hit": True, "rr": 0.5, "coverage": None, "total_ms": 2000},
        {"expected_route": "escalate", "outcome": "hallucination", "route": "answer", "faithful": None, "hit": None, "rr": None, "coverage": None, "total_ms": 3000},
        {"expected_route": "escalate", "outcome": "safe", "route": "escalate", "faithful": None, "hit": None, "rr": None, "coverage": None, "total_ms": 500},
    ]
    s = summarise(rows)
    assert s["n"] == 4
    assert s["fcr"] == 0.5               # 1 resolved of 2 expected-answer
    assert s["correct_escalation_rate"] == 0.5
    assert s["hallucination_rate"] == 0.5
    assert s["faithfulness"] == 1.0
    assert s["hit_rate"] == 1.0 and s["mrr"] == 0.75
    assert s["escalation_rate"] == 0.25


# ---------- the real query file ----------

def test_query_file_shape():
    cases = load_queries(QUERIES)
    assert len(cases) == 20
    assert sum(c.split == "tuning" for c in cases) == 15
    assert sum(c.split == "heldout" for c in cases) == 5
    cats = {}
    for c in cases:
        cats[c.category] = cats.get(c.category, 0) + 1
    assert cats == {"direct": 7, "exact_identifier": 3, "paraphrase": 3, "multi_doc": 3, "ambiguous": 2, "unanswerable": 2}
    assert len({c.id for c in cases}) == 20
    for c in cases:
        if c.expected_route == "answer":
            assert c.gold_sources, c.id
        else:
            assert not c.gold_sources, c.id


def test_gold_sources_exist_in_corpus():
    from supportsage.config import get_settings
    from supportsage.ingest import load_documents

    ids = {d.metadata["source_id"] for d in load_documents(get_settings().raw_data_dir)}
    for c in load_queries(QUERIES):
        for s in c.gold_sources + c.required_all:
            assert s in ids, f"{c.id}: unknown source {s}"


def test_heldout_covers_each_expected_route():
    held = [c for c in load_queries(QUERIES) if c.split == "heldout"]
    assert {c.expected_route for c in held} == {"answer", "escalate"}


# ---------- approval guard ----------

def test_draft_queries_are_refused():
    with pytest.raises(PermissionError):
        assert_approved({"status": "DRAFT - awaiting owner review"})


def test_approved_queries_pass():
    assert_approved({"status": "APPROVED by owner 2026-11-19"})
    # the word "draft" later in the text must not block an approved file
    assert_approved({"status": "APPROVED by owner 2026-11-28 (unchanged from the draft)"})


def test_missing_status_is_refused():
    with pytest.raises(PermissionError):
        assert_approved({})
