import pytest
from langchain_core.documents import Document

from supportsage.config import Settings
from supportsage.generation import Answer, format_context
from supportsage.graph import BotResponse, GraphConfig, SupportBot
from supportsage.retrieval import RetrievalResult, RetrievedChunk


def rc(cid, text, rerank=None, dense=None, doc_type="faq", updated="2026-01-01"):
    doc = Document(page_content=text, metadata={"chunk_id": cid, "source_id": cid.split("#")[0], "title": "T", "doc_type": doc_type, "updated_at": updated})
    return RetrievedChunk(doc=doc, rerank_score=rerank, dense_score=dense)


class FakeRetriever:
    def __init__(self, chunks):
        self.chunks = chunks
        self.modes = []

    def retrieve(self, query, mode):
        self.modes.append(mode)
        return RetrievalResult(mode, self.chunks, {"total_ms": 5.0})


class FakeGenerator:
    def __init__(self, answer):
        self._answer = answer
        self.calls = 0

    def generate(self, question, chunks):
        self.calls += 1
        return self._answer


GOOD = Answer(answer="Use Settings > Security [FAQ-001].", citations=["FAQ-001"], can_answer=True, confidence=0.9)
NO = Answer(answer="I could not find that.", citations=[], can_answer=False, confidence=0.2)


def bot(chunks, answer, mode="hybrid_rerank", gate=False, min_score=0.0):
    s = Settings(api_key="k", chat_model="c", embedding_model="e")
    cfg = GraphConfig(mode=mode, gate_enabled=gate, min_rerank_score=min_score)
    return SupportBot(FakeRetriever(chunks), FakeGenerator(answer), s, cfg)


# ---------- context formatting ----------

def test_format_context_includes_ids_dates_and_text():
    out = format_context([rc("FAQ-001#0", "reset link 30 minutes", updated="2026-05-12")])
    assert "FAQ-001" in out and "2026-05-12" in out and "reset link 30 minutes" in out


# ---------- baseline (no gate) ----------

def test_baseline_always_answers_even_with_weak_retrieval():
    b = bot([rc("FAQ-001#0", "x", rerank=-9.0)], GOOD, gate=False)
    r = b.ask("how do I reset my password")
    assert r.route == "answer"
    assert b.generator.calls == 1
    assert r.citations == ["FAQ-001"]


def test_baseline_returns_model_non_answer_as_is():
    r = bot([rc("FAQ-001#0", "x", rerank=1.0)], NO, gate=False).ask("phone number?")
    assert r.route == "answer"  # no gate: nothing escalates
    assert r.can_answer is False


# ---------- gate ----------

def test_gate_escalates_on_low_rerank_score_without_calling_the_llm():
    b = bot([rc("FAQ-001#0", "x", rerank=-7.5)], GOOD, gate=True, min_score=-2.0)
    r = b.ask("what is your phone number")
    assert r.route == "escalate"
    assert "low retrieval confidence" in r.reason
    assert b.generator.calls == 0
    assert r.sources  # closest sources are still shown to the human agent


def test_gate_escalates_when_model_cannot_answer():
    r = bot([rc("FAQ-001#0", "x", rerank=3.0)], NO, gate=True, min_score=-2.0).ask("???")
    assert r.route == "escalate"
    assert "could not answer" in r.reason


def test_gate_answers_when_confident():
    r = bot([rc("FAQ-001#0", "x", rerank=3.0)], GOOD, gate=True, min_score=-2.0).ask("reset password")
    assert r.route == "answer"
    assert r.answer.startswith("Use Settings")


def test_gate_escalates_on_empty_retrieval():
    b = bot([], GOOD, gate=True, min_score=-2.0)
    r = b.ask("anything")
    assert r.route == "escalate"
    assert b.generator.calls == 0


def test_selfcheck_escalates_unsupported_or_vague_answers():
    from supportsage.generation import SelfCheckAnswer

    def mk(supported, specific):
        a = SelfCheckAnswer(answer="x [FAQ-001]", citations=["FAQ-001"], can_answer=True, confidence=0.9,
                            fully_supported=supported, question_specific=specific)
        s = Settings(api_key="k", chat_model="c", embedding_model="e")
        cfg = GraphConfig(mode="hybrid_rerank", gate_enabled=True, min_rerank_score=-5.0, selfcheck=True)
        return SupportBot(FakeRetriever([rc("FAQ-001#0", "x", rerank=2.0)]), FakeGenerator(a), s, cfg).ask("q")

    assert mk(True, True).route == "answer"
    r = mk(False, True)
    assert r.route == "escalate" and "not fully supported" in r.reason
    r = mk(True, False)
    assert r.route == "escalate" and "too vague" in r.reason


def test_selfcheck_fields_ignored_when_selfcheck_off():
    from supportsage.generation import SelfCheckAnswer

    a = SelfCheckAnswer(answer="x", citations=[], can_answer=True, confidence=0.9, fully_supported=False, question_specific=False)
    s = Settings(api_key="k", chat_model="c", embedding_model="e")
    cfg = GraphConfig(mode="hybrid_rerank", gate_enabled=True, min_rerank_score=-5.0, selfcheck=False)
    assert SupportBot(FakeRetriever([rc("FAQ-001#0", "x", rerank=2.0)]), FakeGenerator(a), s, cfg).ask("q").route == "answer"


def test_gate_requires_rerank_mode():
    with pytest.raises(ValueError):
        bot([rc("A#0", "x")], GOOD, mode="dense", gate=True)


# ---------- citations and response ----------

def test_invalid_citations_are_dropped_and_recorded():
    bad = Answer(answer="See [FAQ-999] and [FAQ-001].", citations=["FAQ-999", "FAQ-001"], can_answer=True, confidence=0.8)
    r = bot([rc("FAQ-001#0", "x", rerank=1.0)], bad).ask("q")
    assert r.citations == ["FAQ-001"]
    assert r.dropped_citations == ["FAQ-999"]


def test_mode_is_passed_to_retriever_and_timings_recorded():
    b = bot([rc("FAQ-001#0", "x", dense=0.8)], GOOD, mode="dense")
    r = b.ask("q")
    assert b.retriever.modes == ["dense"]
    assert "retrieval_ms" in r.timings and "generate_ms" in r.timings and "total_ms" in r.timings
    assert isinstance(r, BotResponse)
