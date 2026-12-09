"""Agent loop: the model decides when to search the docs or query the data, then answers with sources."""

from __future__ import annotations

from dataclasses import dataclass, field

from agent.config import Settings, get_settings
from agent.llm import LLM
from agent.tools import TOOL_SPECS, Retriever, SqlTool

SYSTEM_PROMPT = """Você é o assistente de Performance de Atendimento da Lar Digital.
Responde a liderança e os analistas em português, de forma curta e direta.

Regras:
- Para definições, metas, regras, causas e decisões, use search_docs. Não responda de memória.
- Para números (volume, SLA, CSAT, utilização, por semana, motivo ou canal), use run_sql nas tabelas de KPI.
  Taxas estão de 0 a 1: apresente como porcentagem com uma casa decimal.
- Se a pergunta pedir quanto um indicador subiu, caiu ou variou, consulte as colunas de variação semanal
  (contacts_wow, sla_pct_wow_pp, csat_pct_wow_pp) ou calcule a diferença contra o período anterior, e diga a
  variação de forma explícita (em pontos percentuais, p.p., para taxas), junto com o valor do período e o valor
  anterior. Não basta informar só o nível.
- Se a pergunta pedir número e explicação, use as duas ferramentas.
- Cite as fontes no fim, no formato [fonte: nome-do-documento] ou [fonte: SQL].
- Se a informação não estiver na documentação nem nos dados, diga que não encontrou. Não invente.
"""
MAX_STEPS = 6


@dataclass
class Answer:
    text: str
    sources: list[str] = field(default_factory=list)
    sql: list[str] = field(default_factory=list)
    retrieved: list[dict] = field(default_factory=list)


class KpiAgent:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.llm = LLM(self.settings)
        self.retriever = Retriever(self.settings, self.llm)
        self.sql = SqlTool(self.settings)

    def ask(self, question: str) -> Answer:
        history = [self.llm.user_message(question)]
        answer = Answer(text="")
        for _ in range(MAX_STEPS):
            turn = self.llm.chat(SYSTEM_PROMPT, history, TOOL_SPECS)
            if not turn.tool_calls:
                answer.text = turn.text.strip()
                return answer
            results = []
            for call in turn.tool_calls:
                if call.name == "search_docs":
                    hits = self.retriever.search(call.arguments.get("query", question))
                    answer.retrieved.extend(hits)
                    answer.sources.extend(h["doc"] for h in hits if h["doc"] not in answer.sources)
                    result = {"trechos": [{"documento": h["doc"], "secao": h["section"], "texto": h["text"]} for h in hits]}
                elif call.name == "run_sql":
                    answer.sql.append(call.arguments.get("sql", ""))
                    result = self.sql.run(call.arguments.get("sql", ""))
                else:
                    result = {"error": f"ferramenta desconhecida: {call.name}"}
                results.append((call, result))
            history.extend(self.llm.tool_results(turn, results))
        answer.text = "Não consegui concluir a resposta dentro do limite de passos."
        return answer


if __name__ == "__main__":
    import sys

    response = KpiAgent().ask(" ".join(sys.argv[1:]) or "Por que o SLA caiu em abril de 2026?")
    print(response.text)
    if response.sql:
        print("\nSQL:", *response.sql, sep="\n")
