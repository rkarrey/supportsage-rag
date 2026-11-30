"""The LangGraph flow.

    retrieve -> [gate: confident?] -> generate -> [gate: model could answer?] -> answer
                      |                                   |
                      +-----------> escalate <------------+

With ``gate_enabled=False`` (iterations 0-2) the graph is simply retrieve -> generate -> answer and
never escalates; the gate is iteration 3 (see docs/design.md section 6).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from supportsage.config import Settings, get_settings
from supportsage.generation import Answer, Generator
from supportsage.prompts import ESCALATION_MESSAGE
from supportsage.retrieval import MODES, RetrievedChunk


@dataclass
class GraphConfig:
    mode: str = "hybrid_rerank"        # dense | hybrid | hybrid_rerank
    gate_enabled: bool = False         # iteration 3: confidence gate and escalation
    min_rerank_score: float = 0.0      # gate threshold on the top cross-encoder score (tuned in iteration 3)
    selfcheck: bool = False            # iteration 3b: the model reports whether it stayed within the passages


# The configuration frozen before the held-out run (docs/decision-log.md D-012 and D-015).
FINAL_CONFIG = GraphConfig(mode="hybrid_rerank", gate_enabled=True, min_rerank_score=-3.0)


def make_config(mode: str, gate: bool, threshold: float = FINAL_CONFIG.min_rerank_score) -> GraphConfig:
    """Build a config; the gate uses rerank scores, so it only applies in hybrid_rerank mode."""
    return GraphConfig(mode=mode, gate_enabled=bool(gate) and mode == "hybrid_rerank", min_rerank_score=threshold)


@dataclass
class BotResponse:
    question: str
    route: str                          # "answer" or "escalate"
    answer: str
    citations: list[str]
    can_answer: bool | None
    confidence: float | None
    reason: str
    sources: list[dict]                 # retrieved chunks shown to the user or the human agent
    dropped_citations: list[str] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    mode: str = ""


class State(TypedDict, total=False):
    question: str
    chunks: list[RetrievedChunk]
    result: Answer | None
    route: str
    reason: str
    timings: dict[str, float]


def _top_rerank_score(chunks: list[RetrievedChunk]) -> float | None:
    scores = [c.rerank_score for c in chunks if c.rerank_score is not None]
    return max(scores) if scores else None


class SupportBot:
    def __init__(self, retriever: Any, generator: Generator, settings: Settings | None = None, config: GraphConfig | None = None):
        self.retriever = retriever
        self.generator = generator
        self.s = settings or get_settings()
        self.cfg = config or GraphConfig()
        if self.cfg.mode not in MODES:
            raise ValueError(f"unknown mode {self.cfg.mode!r}")
        if self.cfg.gate_enabled and self.cfg.mode != "hybrid_rerank":
            raise ValueError("the confidence gate uses rerank scores, so it needs mode='hybrid_rerank'")
        self.graph = self._build()

    # ----- nodes -----
    def _retrieve(self, state: State) -> State:
        t = time.perf_counter()
        res = self.retriever.retrieve(state["question"], mode=self.cfg.mode)
        timings = dict(state.get("timings", {}))
        timings["retrieval_ms"] = (time.perf_counter() - t) * 1000
        timings.update({f"r_{k}": v for k, v in res.timings.items()})
        return {"chunks": res.chunks, "timings": timings}

    def _grade_retrieval(self, state: State) -> State:
        if not self.cfg.gate_enabled:
            return {"route": "generate"}
        chunks = state["chunks"]
        top = _top_rerank_score(chunks)
        if not chunks or top is None or top < self.cfg.min_rerank_score:
            shown = "no results" if top is None else f"top score {top:.2f} < {self.cfg.min_rerank_score:.2f}"
            return {"route": "escalate", "reason": f"low retrieval confidence ({shown})"}
        return {"route": "generate"}

    def _generate(self, state: State) -> State:
        t = time.perf_counter()
        result = self.generator.generate(state["question"], state["chunks"])
        timings = dict(state["timings"])
        timings["generate_ms"] = (time.perf_counter() - t) * 1000
        return {"result": result, "timings": timings}

    def _grade_answer(self, state: State) -> State:
        result = state["result"]
        if self.cfg.gate_enabled and not result.can_answer:
            return {"route": "escalate", "reason": "the model could not answer from the retrieved passages"}
        if self.cfg.gate_enabled and self.cfg.selfcheck:
            if not getattr(result, "question_specific", True):
                return {"route": "escalate", "reason": "the question is too vague to answer reliably"}
            if not getattr(result, "fully_supported", True):
                return {"route": "escalate", "reason": "the draft answer was not fully supported by the passages"}
        return {"route": "answer", "reason": ""}

    def _escalate(self, state: State) -> State:
        return {"route": "escalate"}

    # ----- wiring -----
    def _build(self):
        g = StateGraph(State)
        g.add_node("retrieve", self._retrieve)
        g.add_node("grade_retrieval", self._grade_retrieval)
        g.add_node("generate", self._generate)
        g.add_node("grade_answer", self._grade_answer)
        g.add_node("escalate", self._escalate)
        g.add_edge(START, "retrieve")
        g.add_edge("retrieve", "grade_retrieval")
        g.add_conditional_edges("grade_retrieval", lambda s: s["route"], {"generate": "generate", "escalate": "escalate"})
        g.add_edge("generate", "grade_answer")
        g.add_conditional_edges("grade_answer", lambda s: s["route"], {"answer": END, "escalate": "escalate"})
        g.add_edge("escalate", END)
        return g.compile()

    # ----- public API -----
    def ask(self, question: str) -> BotResponse:
        t0 = time.perf_counter()
        state = self.graph.invoke({"question": question, "timings": {}})
        timings = dict(state.get("timings", {}))
        timings["total_ms"] = (time.perf_counter() - t0) * 1000

        chunks: list[RetrievedChunk] = state.get("chunks", [])
        sources = [
            {
                "chunk_id": c.chunk_id,
                "source_id": c.source_id,
                "title": c.doc.metadata.get("title", ""),
                "doc_type": c.doc.metadata.get("doc_type", ""),
                "updated_at": c.doc.metadata.get("updated_at", ""),
                "text": c.text,
                "dense_score": c.dense_score,
                "bm25_score": c.bm25_score,
                "rrf_score": c.rrf_score,
                "rerank_score": c.rerank_score,
            }
            for c in chunks
        ]
        route = state["route"]
        result: Answer | None = state.get("result")

        if route == "escalate":
            return BotResponse(
                question=question, route="escalate", answer=ESCALATION_MESSAGE, citations=[],
                can_answer=result.can_answer if result else None,
                confidence=result.confidence if result else None,
                reason=state.get("reason", ""), sources=sources, timings=timings, mode=self.cfg.mode,
            )

        valid = {c.source_id for c in chunks}
        kept = [c for c in result.citations if c in valid]
        dropped = [c for c in result.citations if c not in valid]
        return BotResponse(
            question=question, route="answer", answer=result.answer, citations=kept,
            can_answer=result.can_answer, confidence=result.confidence, reason="",
            sources=sources, dropped_citations=dropped, timings=timings, mode=self.cfg.mode,
        )


def build_bot(config: GraphConfig | None = None, settings: Settings | None = None, embeddings=None) -> SupportBot:
    """Wire the real retriever and the Nebius generator."""
    from supportsage.generation import LLMGenerator
    from supportsage.retrieval import build_retriever

    settings = settings or get_settings()
    config = config or GraphConfig()
    retriever = build_retriever(settings, embeddings=embeddings, with_reranker=(config.mode == "hybrid_rerank"))
    return SupportBot(retriever, LLMGenerator(settings, selfcheck=config.selfcheck), settings, config)
