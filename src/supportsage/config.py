"""Central configuration. All provider settings come from environment variables (.env).

Swapping the model provider (Nebius, OpenAI, a local server) is a change to .env only.
The API key is never logged or printed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # Provider (OpenAI-compatible endpoint)
    api_key: str = field(default_factory=lambda: _get("NEBIUS_API_KEY"), repr=False)
    base_url: str = field(default_factory=lambda: _get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/"))
    chat_model: str = field(default_factory=lambda: _get("CHAT_MODEL"))
    judge_model: str = field(default_factory=lambda: _get("JUDGE_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash-1017"))
    embedding_model: str = field(default_factory=lambda: _get("EMBEDDING_MODEL"))

    # Paths
    raw_data_dir: Path = PROJECT_ROOT / "data" / "raw"
    eval_dir: Path = PROJECT_ROOT / "data" / "eval"
    chroma_dir: Path = PROJECT_ROOT / ".chroma"
    results_dir: Path = PROJECT_ROOT / "eval" / "results"

    # Retrieval settings (starting points; tuned in the iterations, see docs/decision-log.md)
    chunk_size: int = 500
    chunk_overlap: int = 100
    top_k_candidates: int = 20
    top_k_final: int = 5
    rrf_k: int = 60
    dense_weight: float = 0.5
    bm25_weight: float = 0.5
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    structured_output_method: str = "json_schema"  # how the chat model returns the structured Answer

    def missing(self) -> list[str]:
        """Names of required settings that are empty."""
        required = {
            "NEBIUS_API_KEY": self.api_key,
            "NEBIUS_BASE_URL": self.base_url,
            "CHAT_MODEL": self.chat_model,
            "EMBEDDING_MODEL": self.embedding_model,
        }
        return [name for name, value in required.items() if not value]


def get_settings() -> Settings:
    return Settings()
