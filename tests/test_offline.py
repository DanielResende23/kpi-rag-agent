"""Tests that run without an API key: chunking and the SQL guardrails."""

from pathlib import Path

import pytest

from agent.config import get_settings
from agent.ingest import chunk_markdown
from agent.tools import SqlTool

KNOWLEDGE = Path(__file__).resolve().parents[1] / "knowledge"


def test_every_chunk_keeps_the_document_title():
    path = KNOWLEDGE / "01-definicao-de-kpis.md"
    chunks = chunk_markdown(path.stem, path.read_text(encoding="utf-8"))
    assert len(chunks) > 3
    assert all(c["text"].startswith("Definição dos KPIs de Atendimento") for c in chunks)


def test_chunk_ids_are_unique_across_the_knowledge_base():
    ids = [c["chunk_id"] for p in KNOWLEDGE.glob("*.md") for c in chunk_markdown(p.stem, p.read_text(encoding="utf-8"))]
    assert len(ids) == len(set(ids))


@pytest.fixture(scope="module")
def sql():
    return SqlTool(get_settings())


def test_select_returns_rows(sql):
    result = sql.run("select week_start, sla_pct from kpi_weekly order by sla_pct limit 1")
    assert result["columns"] == ["week_start", "sla_pct"]
    assert round(result["rows"][0][1], 3) == 0.742


@pytest.mark.parametrize("statement", [
    "drop view kpi_weekly",
    "delete from kpi_weekly",
    "select 1; drop view kpi_weekly",
    "copy kpi_weekly to 'x.csv'",
    "attach 'other.db'",
])
def test_only_read_only_queries_are_allowed(sql, statement):
    assert "error" in sql.run(statement)


def test_results_are_capped(sql):
    result = sql.run("select * from kpi_weekly_reason")
    assert len(result["rows"]) <= 60


@pytest.mark.parametrize("statement", [
    "select * from read_text('pyproject.toml')",
    "select * from read_csv('knowledge/01-definicao-de-kpis.md')",
    "select * from glob('C:/Users/*')",
    "select * from glob('*')",
    "copy (select * from kpi_weekly) to 'leak.csv'",
    "with x as (select 1) select * from read_blob('.env')",
])
def test_file_access_is_rejected(sql, statement):
    assert "error" in sql.run(statement)


@pytest.mark.parametrize("statement", [
    "select * from read_text('pyproject.toml')",
    "select * from read_csv('knowledge/01-definicao-de-kpis.md')",
    "select * from glob('*')",
    "copy (select 1) to 'leak.csv'",
    "set enable_external_access = true",
])
def test_engine_blocks_file_access_even_without_the_keyword_filter(sql, statement):
    """The connection itself refuses: the denylist is only a second layer."""
    import duckdb

    with pytest.raises(duckdb.Error):
        sql.con.execute(statement).fetchall()
    assert not Path("leak.csv").exists()


def test_normal_select_still_works_after_lockdown(sql):
    result = sql.run(
        "with w as (select week_start, contacts from kpi_weekly) "
        "select count(*) as n from w join kpi_weekly_channel c using (week_start)"
    )
    assert result["rows"][0][0] > 0
