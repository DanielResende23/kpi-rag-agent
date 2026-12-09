"""The two tools the agent can call: search the docs, and run read-only SQL on the KPI tables."""

from __future__ import annotations

import json
import re

import duckdb
import numpy as np
import pandas as pd

from agent.config import Settings
from agent.llm import LLM

TABLES = ("kpi_weekly", "kpi_weekly_reason", "kpi_weekly_channel")
# Second layer only: the real guardrail is the DuckDB connection itself (see SqlTool), which has no file or
# network access. This denylist rejects writes and file/extension functions before they reach the engine.
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|import|install|load|pragma|set|reset|"
    r"call|checkpoint|vacuum|use|glob|httpfs|read_\w+|\w+_scan|sniff_csv|query_table|getenv)\b",
    re.I,
)
MAX_ROWS = 60

TOOL_SPECS = [
    {
        "name": "search_docs",
        "description": (
            "Busca trechos na documentação de atendimento da Lar Digital: definições de KPIs, política de SLA, "
            "post-mortems, chatbot, capacity, weekly review, dicionário de dados e playbooks. Use para perguntas "
            "sobre regras, metas, definições, causas e decisões."
        ),
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Pergunta ou termos de busca em português."}},
            "required": ["query"],
        },
    },
    {
        "name": "run_sql",
        "description": (
            "Executa uma consulta SELECT (DuckDB) para obter números. Taxas estão de 0 a 1. Tabelas (grão semanal, "
            "week_start = segunda-feira, datas no formato 'AAAA-MM-DD'):\n"
            "- kpi_weekly(week_start, active_contracts, contacts, bot_contained, human_contacts, met_sla_contacts, "
            "workload_minutes, capacity_minutes, contact_rate_per_1k_day, sla_pct, aht_minutes, utilization, "
            "reopen_pct, csat_pct, bot_containment_pct, contacts_wow, sla_pct_wow_pp, csat_pct_wow_pp)\n"
            "  Variação contra a semana anterior: contacts_wow (variação relativa do volume, em fração: -0,12 = -12%), "
            "sla_pct_wow_pp e csat_pct_wow_pp (diferença da taxa, em fração: -0,05 = -5 p.p.). "
            "Use-as quando a pergunta for quanto algo subiu, caiu ou variou.\n"
            "- kpi_weekly_reason(week_start, contact_reason, contacts, sla_pct)\n"
            "- kpi_weekly_channel(week_start, channel, human_contacts, frt_p50_minutes, frt_p90_minutes, sla_pct)"
        ),
        "parameters": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "Uma única consulta SELECT."}},
            "required": ["sql"],
        },
    },
]


class Retriever:
    def __init__(self, settings: Settings, llm: LLM):
        self.settings = settings
        self.llm = llm
        self.index = pd.read_parquet(settings.index_path)
        self.matrix = np.vstack(self.index["embedding"].to_numpy())

    def search(self, query: str, k: int | None = None) -> list[dict]:
        query_vector = self.llm.embed([query], is_query=True)[0]
        scores = self.matrix @ query_vector
        top = np.argsort(-scores)[: k or self.settings.top_k]
        return [
            {"chunk_id": self.index.at[i, "chunk_id"], "doc": self.index.at[i, "doc"], "section": self.index.at[i, "section"],
             "score": round(float(scores[i]), 3), "text": self.index.at[i, "text"]}
            for i in top
        ]


class SqlTool:
    """Read-only access: an in-memory DuckDB holding a copy of the exported Parquet files.

    The tables are loaded into memory first; then external access is switched off and the configuration is
    locked, so file functions (read_text, read_csv, glob, COPY ... TO, ATTACH) fail inside the engine even if
    a query gets past the keyword filter.
    """

    def __init__(self, settings: Settings):
        self.con = duckdb.connect(":memory:")
        for table in TABLES:
            path = (settings.data_dir / f"{table}.parquet").as_posix()
            self.con.execute(f"create table {table} as select * from read_parquet('{path}')")
        self.con.execute("set enable_external_access = false")
        self.con.execute("set lock_configuration = true")

    def run(self, sql: str) -> dict:
        statement = sql.strip().rstrip(";")
        if not statement.lower().startswith(("select", "with")) or ";" in statement or FORBIDDEN.search(statement):
            return {"error": "Apenas uma consulta SELECT é permitida."}
        try:
            df = self.con.execute(f"select * from ({statement}) limit {MAX_ROWS}").df()
        except duckdb.Error as exc:
            return {"error": str(exc).splitlines()[0]}
        # JSON round trip turns dates into ISO strings and decimals into floats
        rows = json.loads(df.to_json(orient="values", date_format="iso", double_precision=6))
        return {"columns": list(df.columns), "rows": rows}
