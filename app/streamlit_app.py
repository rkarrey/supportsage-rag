"""SupportSage chat UI (Streamlit).

    uv run streamlit run app/streamlit_app.py

Needs the index built first (uv run python -m supportsage.indexing) and the 'ui' and 'rerank' extras.
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from supportsage.config import get_settings  # noqa: E402
from supportsage.graph import FINAL_CONFIG, SupportBot, make_config  # noqa: E402

st.set_page_config(page_title="SupportSage", page_icon="💬", layout="wide")

EXAMPLES = [
    "How long is the password reset link valid?",
    "What does error BIL-3021 mean?",
    "Can guests edit tasks, and how many guests can a Team workspace have?",
    "Can I import my projects from Jira?",
    "It's not working",
]


@st.cache_resource(show_spinner="Loading indexes and models (first run only)...")
def load_parts():
    """Heavy objects shared by every question: retriever (Chroma, BM25, reranker) and the answer model."""
    from supportsage.generation import LLMGenerator
    from supportsage.retrieval import build_retriever

    settings = get_settings()
    retriever = build_retriever(settings, with_reranker=True)
    retriever.reranker.score("warm-up", ["warm-up"])  # load the cross-encoder now so the first question is not slow
    return settings, retriever, LLMGenerator(settings)


def render_sources(response):
    with st.expander(f"Retrieved sources ({len(response.sources)})"):
        for s in response.sources:
            scores = []
            if s["dense_score"] is not None:
                scores.append(f"similarity {s['dense_score']:.2f}")
            if s["bm25_score"] is not None:
                scores.append(f"keyword {s['bm25_score']:.1f}")
            if s["rerank_score"] is not None:
                scores.append(f"rerank {s['rerank_score']:.2f}")
            cited = s["source_id"] in response.citations
            st.markdown(f"**{'✅ ' if cited else ''}{s['source_id']}**: {s['title']}  \n`{s['chunk_id']}` · " + " · ".join(scores))
            st.caption(s["text"])


def render_response(response):
    if response.route == "escalate":
        st.warning("**Escalated to a human agent.** " + (f"Reason: {response.reason}." if response.reason else ""))
    st.markdown(response.answer)
    if response.citations:
        st.caption("Sources cited: " + ", ".join(response.citations))
    t = response.timings
    cols = st.columns(3)
    cols[0].metric("Total", f"{t['total_ms'] / 1000:.1f}s")
    cols[1].metric("Retrieval", f"{t.get('retrieval_ms', 0) / 1000:.1f}s")
    cols[2].metric("Generation", f"{t.get('generate_ms', 0) / 1000:.1f}s")
    render_sources(response)


with st.sidebar:
    st.title("SupportSage")
    st.caption("Support bot for the fictional CloudDesk product. Hybrid search, reranking and escalation to a human.")
    mode = st.selectbox(
        "Retrieval mode", ["hybrid_rerank", "hybrid", "dense"],
        help="dense = baseline (iteration 0), hybrid = + keyword search (1), hybrid_rerank = + reranker (2)",
    )
    gate = st.toggle("Escalation gate", value=True, disabled=(mode != "hybrid_rerank"),
                     help="Escalate to a human when retrieval confidence is low or the model cannot answer. Needs hybrid_rerank.")
    threshold = st.slider("Gate score threshold", -8.0, 4.0, float(FINAL_CONFIG.min_rerank_score), 0.25,
                          disabled=(mode != "hybrid_rerank" or not gate),
                          help="Escalate when the best rerank score is below this. The evaluated setting is -3.0.")
    st.divider()
    st.markdown("**Try an example**")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state["pending"] = ex
    if st.button("Clear chat", use_container_width=True):
        st.session_state["history"] = []
        st.rerun()

st.header("Ask about CloudDesk")
st.caption("Answers are drawn only from the 40-document knowledge base. If the bot is not confident, it hands over to a human.")

settings = None
try:
    settings, retriever, generator = load_parts()
except Exception as e:  # missing index, key or model download problems
    st.error(f"Could not start: {type(e).__name__}: {e}")
    st.info("Build the index first with `uv run python -m supportsage.indexing` and check `.env`.")
    st.stop()

history = st.session_state.setdefault("history", [])
for turn in history:
    with st.chat_message("user"):
        st.write(turn["question"])
    with st.chat_message("assistant"):
        render_response(turn["response"])

question = st.chat_input("Ask a support question...") or st.session_state.pop("pending", None)
if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching the knowledge base..."):
            bot = SupportBot(retriever, generator, settings, make_config(mode, gate, threshold))
            try:
                response = bot.ask(question)
            except Exception as e:
                st.error(f"Something went wrong: {type(e).__name__}: {e}")
                st.stop()
        render_response(response)
    history.append({"question": question, "response": response})
