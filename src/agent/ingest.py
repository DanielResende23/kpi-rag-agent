"""Split the knowledge base into chunks by markdown section and embed them.

Usage: uv run python -m agent.ingest
"""

from __future__ import annotations

import re

import pandas as pd

from agent.config import get_settings
from agent.llm import LLM

MAX_CHARS = 1200


def chunk_markdown(doc_name: str, text: str) -> list[dict]:
    """One chunk per `##` section, prefixed with the document title so each chunk stands alone."""
    title = text.splitlines()[0].lstrip("# ").strip()
    sections = re.split(r"\n(?=## )", text)
    chunks = []
    for section in sections:
        heading = section.splitlines()[0].lstrip("# ").strip()
        body = section.strip()
        for start in range(0, len(body), MAX_CHARS):
            piece = body[start:start + MAX_CHARS]
            chunks.append({
                "chunk_id": f"{doc_name}#{len(chunks)}",
                "doc": doc_name,
                "section": heading if heading != title else "Introdução",
                "text": f"{title}\n\n{piece}" if heading != title else piece.lstrip("# "),
            })
    return chunks


def build_index() -> pd.DataFrame:
    settings = get_settings()
    rows = []
    for path in sorted(settings.knowledge_dir.glob("*.md")):
        rows.extend(chunk_markdown(path.stem, path.read_text(encoding="utf-8")))
    index = pd.DataFrame(rows)
    vectors = LLM(settings).embed(index["text"].tolist())
    index["embedding"] = list(vectors)
    index.attrs["provider"] = settings.provider
    settings.index_path.parent.mkdir(parents=True, exist_ok=True)
    index.to_parquet(settings.index_path, index=False)
    print(f"{len(index)} chunks from {index['doc'].nunique()} documents -> {settings.index_path.name}")
    return index


if __name__ == "__main__":
    build_index()
