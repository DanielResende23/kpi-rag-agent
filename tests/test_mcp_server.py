"""The MCP server, tested in-process: no subprocess, no API key, no network."""

import asyncio
import json

import pytest
from mcp import Client

from agent import mcp_server


def _call(coro_factory):
    async def runner():
        async with Client(mcp_server.server) as client:
            return await coro_factory(client)

    return asyncio.run(runner())


def _payload(result) -> dict:
    if result.structured_content is not None:
        data = result.structured_content
        return data.get("result", data) if set(data) == {"result"} else data
    return json.loads(result.content[0].text)


def test_lists_the_two_agent_tools():
    tools = _call(lambda c: c.list_tools()).tools
    assert sorted(t.name for t in tools) == ["run_sql", "search_docs"]
    run_sql = next(t for t in tools if t.name == "run_sql")
    assert "kpi_weekly" in run_sql.description
    assert run_sql.input_schema["required"] == ["sql"]


def test_run_sql_answers_a_safe_query():
    result = _call(lambda c: c.call_tool("run_sql", {"sql": "select min(sla_pct) as pior from kpi_weekly"}))
    data = _payload(result)
    assert data["columns"] == ["pior"]
    assert round(data["rows"][0][0], 3) == 0.742


@pytest.mark.parametrize("statement", [
    "drop table kpi_weekly",
    "select * from read_text('.env')",
    "copy (select * from kpi_weekly) to 'leak.csv'",
])
def test_run_sql_rejects_unsafe_queries(statement):
    data = _payload(_call(lambda c: c.call_tool("run_sql", {"sql": statement})))
    assert "error" in data
    assert "rows" not in data


def test_search_docs_without_api_key_returns_a_clear_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(mcp_server, "_state", {})
    data = _payload(_call(lambda c: c.call_tool("search_docs", {"query": "meta de SLA"})))
    assert "search_docs indisponível" in data["error"]
