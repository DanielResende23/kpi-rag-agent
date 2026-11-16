"""Settings read from .env. The provider is swappable: gemini (default) or openai."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DEFAULT_MODELS = {
    "gemini": {"chat": "gemini-3.5-flash-lite", "embedding": "gemini-embedding-001"},
    "openai": {"chat": "gpt-4.1-mini", "embedding": "text-embedding-3-small"},
}


@dataclass(frozen=True)
class Settings:
    provider: str
    chat_model: str
    embedding_model: str
    knowledge_dir: Path = ROOT / "knowledge"
    data_dir: Path = ROOT / "data"
    index_path: Path = ROOT / "data" / "index.parquet"
    top_k: int = 4


def get_settings() -> Settings:
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError(f"LLM_PROVIDER must be one of {list(DEFAULT_MODELS)}, got {provider!r}")
    defaults = DEFAULT_MODELS[provider]
    return Settings(
        provider=provider,
        chat_model=os.getenv("CHAT_MODEL", defaults["chat"]),
        embedding_model=os.getenv("EMBEDDING_MODEL", defaults["embedding"]),
    )
