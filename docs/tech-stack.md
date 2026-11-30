# SupportSage RAG: Tech Stack and Purpose

**Project:** SupportSage, a hybrid-search customer support bot with confidence-based escalation (Week 2, Project 4: Customer Support KB with Hybrid Search).
**Track:** Code-heavy, LangChain + LangGraph.

> Status: proposed stack. Provider details (Nebius model names, OpenAI-compatible endpoint) are to be verified before building.

## 1. Setup and environment
| Tool | Purpose |
|---|---|
| Python 3.12 + `uv` | Runtime and dependency management (matches the instructor's `pyproject.toml` setup) |
| `.env` + `python-dotenv` | Keeps the Nebius key and model names out of the code |
| Git + GitHub | Version control and the submission link |

## 2. Data and ingestion
| Tool | Purpose |
|---|---|
| Synthetic corpus (JSON/Markdown) | Fictional product's FAQs, manuals and past tickets, including multi-doc and unanswerable test cases |
| LangChain document loaders + custom cleaning | Load files, strip markup and boilerplate, attach metadata (doc type, product area, date) |
| Re-index script | Rebuilds the index when documents change (freshness requirement) |

## 3. Chunking and embedding
| Tool | Purpose |
|---|---|
| `RecursiveCharacterTextSplitter` | Fixed-size chunking (the chosen strategy) |
| Semantic chunker (LangChain experimental) | Optional last iteration only, for a fixed vs. semantic comparison if time remains |
| One Nebius embedding model (local BGE only as a fallback) | Turns chunks into vectors; chunk size matched to the model |

## 4. Storage and retrieval
| Tool | Purpose |
|---|---|
| Chroma | Local vector store for dense (semantic) search |
| BM25 (`rank-bm25`) | Keyword search for exact matches such as order IDs and error codes |
| `EnsembleRetriever` (RRF) | Fuses dense and BM25 results into one ranked list (hybrid) |
| Cross-encoder reranker (`sentence-transformers`, local) | Reorders top candidates for precision; source of the before/after rerank metrics |

## 5. Generation and the "I don't know" path
| Tool | Purpose |
|---|---|
| Nebius chat model via `ChatOpenAI` | Writes answers grounded in retrieved chunks, with citations |
| LangGraph | Flow: retrieve → rerank → confidence check → answer **or** escalate to a human |
| Pydantic structured output | Forces `answer`, `citations` and `confidence` into a fixed shape |

## 6. Evaluation
| Tool | Purpose |
|---|---|
| Python scripts, `pandas` | Run the 20 queries and write result tables (CSV and Markdown) |
| LLM-as-judge (Nebius) | Scores faithfulness; marks each query resolved or escalated |
| Metrics code | Hit rate and MRR (chunking and rerank comparisons), first-contact resolution rate, p50/p95 latency |
| LangSmith (optional, free tier) | Tracing, as evidence of iterations |

## 7. Interface (bonus)
| Tool | Purpose |
|---|---|
| Streamlit | Chat UI showing the answer, citations, confidence and an escalation banner |

## 8. Submission artifacts
| Tool | Purpose |
|---|---|
| GitHub repo | Code, README and setup steps |
| Google Doc | Project documentation and the evaluation metrics document |
| Screen recorder | Demo video of 5 minutes or less |

## Flow
```
docs → clean → chunk → embed → Chroma ─┐
                         └→ BM25 ──────┼→ RRF fusion → reranker → confidence check
                                       │                          ├─ high → answer + citations
                                       │                          └─ low  → escalate to human
```

## Cost and accounts
| Item | Cost |
|---|---|
| Python, uv, Git, LangChain, LangGraph, Chroma, BM25, Streamlit, local reranker | Free, no account |
| Nebius (embeddings + chat) | Gen Academy credits; needs an API key stored in `.env` |
| LangSmith | Optional, free tier |
| OpenAI, Pinecone, Cohere, Neo4j | Not used |

## Provider flexibility
The model provider is set in one config file, so it can be switched to OpenAI or a local model (Ollama) if Nebius credits run out.
