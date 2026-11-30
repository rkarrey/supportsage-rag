from supportsage.ask import format_response
from supportsage.graph import FINAL_CONFIG, BotResponse


def test_final_config_matches_the_frozen_decision():
    assert FINAL_CONFIG.mode == "hybrid_rerank"
    assert FINAL_CONFIG.gate_enabled is True
    assert FINAL_CONFIG.min_rerank_score == -3.0
    assert FINAL_CONFIG.selfcheck is False


def test_make_config_gate_only_applies_to_rerank_mode():
    from supportsage.graph import make_config

    assert make_config("hybrid_rerank", True).gate_enabled is True
    assert make_config("hybrid_rerank", True).min_rerank_score == -3.0
    assert make_config("hybrid_rerank", False).gate_enabled is False
    assert make_config("dense", True).gate_enabled is False   # the gate needs rerank scores
    assert make_config("hybrid", True, -1.0).min_rerank_score == -1.0


def test_format_response_shows_route_answer_sources_and_time():
    r = BotResponse(
        question="q?", route="answer", answer="Yes [FAQ-001].", citations=["FAQ-001"], can_answer=True, confidence=0.9,
        reason="", sources=[{"chunk_id": "FAQ-001#0", "source_id": "FAQ-001", "title": "Reset", "rerank_score": 8.5, "dense_score": 0.7}],
        timings={"total_ms": 2500.0, "retrieval_ms": 800.0, "generate_ms": 1700.0}, mode="hybrid_rerank",
    )
    out = format_response(r)
    assert "ANSWER" in out and "FAQ-001#0" in out and "rerank=8.50" in out and "2.5s total" in out


def test_format_response_shows_escalation_reason():
    r = BotResponse(question="q?", route="escalate", answer="handing over", citations=[], can_answer=None, confidence=None,
                    reason="low retrieval confidence", sources=[], timings={"total_ms": 100.0}, mode="hybrid_rerank")
    out = format_response(r)
    assert "ESCALATE" in out and "low retrieval confidence" in out
