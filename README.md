# Agente de IA para Performance de Atendimento: RAG + SQL

🇧🇷 Português · [🇺🇸 English](README.en.md)

Um assistente que responde a liderança de atendimento **com fonte**: busca regras, definições e causas na **documentação da operação (RAG)** e consulta os **números reais nas tabelas de KPI (SQL)**, decidindo sozinho qual ferramenta usar. Funciona com **Gemini** ou **OpenAI**, trocando uma variável.

Faz parte da série *Além do Dashboard* e usa os dados do projeto [cx-performance-analytics](https://github.com/DanielResende23/cx-performance-analytics): em vez de abrir o dashboard e procurar o post-mortem, a pessoa pergunta "por que o SLA caiu em abril?" e recebe a causa, o número e de onde veio cada um.

---

## Problema de negócio

Na operação de atendimento, a mesma pergunta chega toda semana por canais diferentes:

- "Qual é a meta de SLA do WhatsApp?"
- "Por que o SLA caiu?"
- "Quanto o chatbot economiza?"
- "Quantos agentes vamos precisar em agosto?"

A resposta está espalhada entre o dashboard, a política de SLA, o post-mortem e o plano de capacity. Um chatbot genérico **inventa números**. A ideia aqui é um agente que **só responde com base no que encontrou** e mostra a fonte.

## Como funciona

```mermaid
flowchart LR
    q[Pergunta] --> agent{Agente<br/>Gemini ou OpenAI}
    agent -->|regras, definições, causas| rag[search_docs<br/>RAG na documentação]
    agent -->|números| sql[run_sql<br/>SELECT nas tabelas de KPI]
    rag --> idx[(43 trechos de 8 documentos<br/>embeddings + similaridade de cosseno)]
    sql --> db[(DuckDB em memória<br/>kpi_weekly · kpi_weekly_reason · kpi_weekly_channel)]
    rag --> agent
    sql --> agent
    agent --> a[Resposta curta<br/>+ fontes citadas]
```

1. **Ingestão** ([`ingest.py`](src/agent/ingest.py)): cada documento é dividido por seção `##`, e cada trecho leva o título do documento para continuar compreensível sozinho. Os embeddings ficam num Parquet.
2. **Busca** ([`tools.py`](src/agent/tools.py)): embedding da pergunta com tarefa de *query* e os 4 trechos mais próximos por similaridade de cosseno.
3. **SQL com guarda-corpos:** só aceita um `SELECT` (ou `WITH`). Bloqueia `DROP`, `DELETE`, `COPY`, `ATTACH`, `PRAGMA`, funções de arquivo (`read_*`, `glob`) e múltiplos comandos, e limita a resposta a 60 linhas. O banco é um DuckDB em memória que carrega as tabelas de KPI e, em seguida, desliga o acesso externo (`enable_external_access = false`) e trava a configuração: mesmo que uma consulta passe pelo filtro de palavras, o motor não lê nem grava arquivos locais (como o `.env`), e há testes que provam isso.
4. **Agente** ([`agent.py`](src/agent/agent.py)): loop de *function calling* com até 6 passos. O prompt de sistema obriga a usar as ferramentas, citar as fontes e dizer "não encontrei" em vez de inventar.
5. **Camada de provedor** ([`llm.py`](src/agent/llm.py)): a mesma interface (`embed`, `chat`) para Gemini e OpenAI, com novas tentativas e espera crescente em erros 429 e 5xx.

## Avaliação

15 perguntas com fatos esperados ([`eval/questions.yaml`](eval/questions.yaml)): 9 só de documentação, 4 só de número, 1 que pede os dois (q11: queda do CSAT pelo SQL e meta pelo documento) e 1 fora do escopo. Por isso as linhas abaixo contam 10 perguntas de documentação e 5 de número. O script ([`eval/run_eval.py`](eval/run_eval.py)) roda o agente de verdade e grava o resultado em [`eval/results.md`](eval/results.md).

| Métrica | Resultado |
|---|---|
| Respostas com todos os fatos esperados | **15 de 15 (100%)** |
| Documento certo entre os 4 trechos recuperados | **10 de 10 (100%)** |
| Usou SQL quando a pergunta pedia número | **5 de 5 (100%)** |
| Pergunta fora do escopo ("faturamento de 2025") | Respondeu que não encontrou, sem inventar |
| Tempo médio por resposta | 5,0 s (Gemini 3.5 Flash Lite, plano gratuito) |

Na primeira rodada, o avaliador marcou como erro a resposta "46,0%" quando o esperado era "46%". A comparação passou a normalizar números (`46,0%` = `46%`, `8,389` = `8.389`), e `--rescore` recalcula a nota a partir das respostas salvas, sem novas chamadas à API.

| Pergunta de causa: busca no post-mortem | Pergunta de número: consulta SQL |
|---|---|
| ![Resposta com fonte](docs/img/01-chat-causa.png) | ![Resposta com SQL](docs/img/02-chat-sql.png) |

## Decisões

- **RAG sem framework.** São cerca de 200 linhas de Python em vez de LangChain: cada passo (fragmentação, busca, ferramentas, loop) fica visível e testável, que é o que importa para explicar e depurar.
- **Fragmentação por seção.** A documentação já tem estrutura (`##`). Dividir por seção mantém regra e contexto juntos, e o título repetido em cada trecho evita trechos órfãos.
- **Número operacional vem do SQL; número de documento vem com citação.** Perguntas sobre "quanto foi" na operação (volume, SLA, CSAT de uma semana) passam pelo SQL, que é a fonte de verdade. Números que só existem nos documentos, como metas, a contenção do chatbot (46%) ou a projeção de capacidade (37,8 agentes/dia), são citados do documento com a fonte.
- **Provedor trocável.** `LLM_PROVIDER=gemini` ou `openai` no `.env`. O agente não conhece o SDK de nenhum dos dois.
- **Avaliação antes de demo.** Um conjunto de perguntas com fatos esperados mede se o agente acerta, busca o documento certo e usa SQL quando precisa, inclusive numa pergunta fora do escopo.

## Como reproduzir

**Pré-requisitos:** [uv](https://docs.astral.sh/uv/) e uma chave do [Gemini](https://aistudio.google.com/apikey) (plano gratuito) ou da OpenAI.

```bash
git clone https://github.com/DanielResende23/kpi-rag-agent.git
cd kpi-rag-agent
uv sync
cp .env.example .env               # preencha GEMINI_API_KEY (ou OPENAI_API_KEY e LLM_PROVIDER=openai)
uv run python -m agent.ingest      # indexa a documentação
uv run python -m agent.agent "Por que o SLA caiu em abril de 2026?"
uv run python eval/run_eval.py     # avaliação com 15 perguntas
uv run streamlit run app.py        # interface de chat
uv run pytest                      # testes sem chave (fragmentação e guarda-corpos do SQL)
```

## Estrutura do repositório

```
knowledge/        # 8 documentos da operação de atendimento (markdown)
data/             # tabelas de KPI em Parquet (vindas do cx-performance-analytics)
src/agent/        # config, llm (Gemini/OpenAI), ingest, tools, agent
eval/             # perguntas de teste, script e resultado
app.py            # interface Streamlit
tests/            # testes offline
```

## Stack

Python · Gemini API (google-genai) · OpenAI API · embeddings · function calling · DuckDB · Streamlit · pytest · uv.

## Licença e dados

Código sob [MIT](LICENSE). Documentos e números são **fictícios**, da operação sintética do projeto cx-performance-analytics. Nenhum dado de cliente foi usado.

---

**Daniel Resende** · Analytics Engineer · [Portfólio](https://danielresende23.github.io/Portfolio) · [LinkedIn](https://www.linkedin.com/in/daniel-resend/)
