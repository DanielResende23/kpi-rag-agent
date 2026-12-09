"""MCP server (stdio) exposing the agent's two tools: search_docs and the read-only run_sql.

It reuses the same classes as the agent (Retriever and SqlTool), so the guardrails are the same: run_sql goes
through the keyword filter and the locked DuckDB connection. search_docs needs an embedding call (and an index
built with an API key); without them it returns a clear error instead of crashing the server.

Usage: uv run python -m agent.mcp_server
"""

from __future__ import annotations

import os

from mcp.server.mcpserver import MCPServer

from agent.config import get_settings
from agent.tools import TOOL_SPECS, Retriever, SqlTool

API_KEY_VARS = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}
DESCRIPTIONS = {spec["name"]: spec["description"] for spec in TOOL_SPECS}

server = MCPServer(
    "kpi-rag-agent",
    instructions=(
        "Ferramentas de Performance de Atendimento da Lar Digital: search_docs busca na documentação da operação "
        "e run_sql executa uma consulta SELECT somente leitura nas tabelas de KPI."
    ),
)
_state: dict[str, object] = {}


def _sql_tool() -> SqlTool:
    if "sql" not in _state:
        _state["sql"] = SqlTool(get_settings())
    return _state["sql"]  # type: ignore[return-value]


def _retriever() -> Retriever:
    """Built on first use. Raises RuntimeError with a readable message when the docs search is unavailable."""
    if "retriever" not in _state:
        settings = get_settings()
        key_var = API_KEY_VARS[settings.provider]
        if not os.getenv(key_var):
            raise RuntimeError(
                f"search_docs indisponível: defina {key_var} no .env (a busca gera o embedding da pergunta "
                f"com o provedor {settings.provider}). run_sql funciona sem chave."
            )
        if not settings.index_path.exists():
            raise RuntimeError(
                "search_docs indisponível: o índice da documentação ainda não foi gerado "
                "(uv run python -m agent.ingest, que precisa de chave de API). run_sql funciona sem chave."
            )
        from agent.llm import LLM

        _state["retriever"] = Retriever(settings, LLM(settings))
    return _state["retriever"]  # type: ignore[return-value]


@server.tool(name="run_sql", description=DESCRIPTIONS["run_sql"])
def run_sql(sql: str) -> dict:
    """Read-only SELECT on the KPI tables (same guardrails as the agent)."""
    return _sql_tool().run(sql)


@server.tool(name="search_docs", description=DESCRIPTIONS["search_docs"])
def search_docs(query: str) -> dict:
    """Top chunks from the operating docs, with document and section."""
    try:
        hits = _retriever().search(query)
    except RuntimeError as exc:
        return {"error": str(exc)}
    return {"trechos": [{"documento": h["doc"], "secao": h["section"], "score": h["score"], "texto": h["text"]} for h in hits]}


if __name__ == "__main__":
    server.run("stdio")
