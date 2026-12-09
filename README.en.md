# AI agent for Customer Support performance: RAG + SQL

[🇧🇷 Português](README.md) · 🇺🇸 English

[![CI](https://github.com/DanielResende23/kpi-rag-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielResende23/kpi-rag-agent/actions/workflows/ci.yml)

An assistant that answers support leadership **with sources**: it searches rules, definitions and causes in the **operating documentation (RAG)** and queries the **real numbers in the KPI tables (SQL)**, deciding by itself which tool to use. It runs on **Gemini** or **OpenAI** by changing one setting.

Part of the *Beyond the Dashboard* series, on top of the [cx-performance-analytics](https://github.com/DanielResende23/cx-performance-analytics) data: instead of opening the dashboard and hunting for the post-mortem, people ask "why did SLA drop in April?" and get the cause, the number and where each came from.

---

## Business problem

The same questions reach the support operation every week through different channels:

- "What is the WhatsApp SLA target?"
- "Why did SLA drop?"
- "How much does the chatbot save?"
- "How many agents will we need in August?"

The answers are spread across the dashboard, the SLA policy, the post-mortem and the capacity plan. A generic chatbot **makes numbers up**. The goal here is an agent that **only answers from what it found** and shows the source.

## How it works

```mermaid
flowchart LR
    q[Question] --> agent{Agent<br/>Gemini or OpenAI}
    agent -->|rules, definitions, causes| rag[search_docs<br/>RAG over the docs]
    agent -->|numbers| sql[run_sql<br/>SELECT on the KPI tables]
    rag --> idx[(43 chunks from 8 documents<br/>embeddings + cosine similarity)]
    sql --> db[(In-memory DuckDB<br/>kpi_weekly · kpi_weekly_reason · kpi_weekly_channel)]
    rag --> agent
    sql --> agent
    agent --> a[Short answer<br/>+ cited sources]
    mcp[MCP server<br/>Claude Desktop · Claude Code] -.->|same tools| rag
    mcp -.-> sql
```

1. **Ingestion** ([`ingest.py`](src/agent/ingest.py)): each document is split by `##` section and every chunk carries the document title so it stands alone. Embeddings are stored in Parquet.
2. **Retrieval** ([`tools.py`](src/agent/tools.py)): the question is embedded as a *query* and the 4 closest chunks are picked by cosine similarity.
3. **SQL with guardrails:** only one `SELECT` (or `WITH`) is accepted. `DROP`, `DELETE`, `COPY`, `ATTACH`, `PRAGMA`, file functions (`read_*`, `glob`) and multiple statements are blocked, and results are capped at 60 rows. The database is an in-memory DuckDB that loads the KPI tables and then turns off external access (`enable_external_access = false`) and locks its configuration: even if a query gets past the keyword filter, the engine cannot read or write local files (such as `.env`), and tests prove it.
4. **Agent** ([`agent.py`](src/agent/agent.py)): a function calling loop of up to 6 steps. The system prompt forces tool use, source citations, and "not found" instead of guessing.
5. **Provider layer** ([`llm.py`](src/agent/llm.py)): the same interface (`embed`, `chat`) for Gemini and OpenAI, with retries and growing waits on 429 and 5xx errors.
6. **MCP server** ([`mcp_server.py`](src/agent/mcp_server.py)): the agent's two tools, `search_docs` and `run_sql`, are also exposed as an [MCP](https://modelcontextprotocol.io) server (official Python SDK, stdio transport). Any MCP client, such as Claude Desktop or Claude Code, can query the docs and the KPI tables through the same classes and guardrails as the agent: the MCP `run_sql` goes through the same filter and the same locked DuckDB. Docs search needs an API key to embed the question (and an index built with a key); without them, `search_docs` returns a clear message instead of crashing the server, and `run_sql` keeps working.

## Evaluation

15 questions with expected facts ([`eval/questions.yaml`](eval/questions.yaml)): 9 docs-only, 4 number-only, 1 that needs both (q11: CSAT drop from SQL and the target from the docs) and 1 out of scope. That is why the rows below count 10 docs questions and 5 number questions. The script ([`eval/run_eval.py`](eval/run_eval.py)) runs the real agent and saves the result to [`eval/results.md`](eval/results.md), with what each answer missed; [`eval/results.csv`](eval/results.csv) also keeps the full answer and the SQL the agent generated for each question.

The grader ([`scoring.py`](src/agent/scoring.py)) is stricter than a keyword search:

- **Numbers with a tolerance.** Expected values come from the KPI tables and the documents, never from the answers. The grader reads numbers in Brazilian or English format (`8.389` = 8389, `74,2%` = 74.2), ignores dates (`06/04/2026` does not count as 6 or 2026) and requires each value within a tolerance (e.g. SLA 74.2 ± 0.05).
- **"No" is not enough.** For q02 (does the bot count in SLA?), the answer must say no **and** give the reason from the definition (out of the denominator, no human response).
- **Explicit out of scope.** For q15 (revenue), the answer must say it did not find the information and must not bring any money amount.

| Metric | Result |
|---|---|
| Answers with every expected fact and number | **15 of 15 (100%)** |
| Right document among the 4 retrieved chunks | **10 of 10 (100%)** |
| Used SQL when the question needed a number | **5 of 5 (100%)** |
| Out-of-scope question ("2025 revenue") | Said it found nothing, no guessing |
| Average time per answer | 7.3 s (Gemini 3.5 Flash Lite, free tier) |

The old keyword check gave 15 of 15. When the grading got stricter, the saved answers were re-graded (`--rescore`, no API calls) and the score dropped to **14 of 15**: q11 asks *how much* CSAT dropped, and the answer gave the level (76.2%) and the target (82%) but not the drop itself (−6.7 p.p. vs the previous week, in `csat_pct_wow_pp`). Before, q11 passed because the text only had to contain "76". The fix went into the agent, not into the grader or the question: the system prompt and the `run_sql` description now tell the agent that, when a question asks how much a metric rose or fell, it should query the week-over-week columns (or compute the difference) and state the change in p.p. together with the period's value and the previous one. In a new full run with the model the result was **15 of 15**; for q11 the answer now gives 76.2%, the 6.6 p.p. drop from 82.9% the week before (within the ±0.1 tolerance around 6.7) and the 82% target. A test makes sure the saved answers, graded by the current rules, keep giving this result.

In the first run the grader also flagged "46,0%" as wrong when "46%" was expected. Comparing numbers instead of text settles that for good.

| Cause question: post-mortem retrieval | Number question: SQL query |
|---|---|
| ![Answer with source](docs/img/01-chat-causa.png) | ![Answer with SQL](docs/img/02-chat-sql.png) |

## Decisions

- **RAG without a framework.** About 200 lines of Python instead of LangChain: every step (chunking, retrieval, tools, loop) is visible and testable, which is what matters to explain and debug it.
- **Chunking by section.** The docs already have structure (`##`). Splitting by section keeps a rule and its context together, and repeating the title avoids orphan chunks.
- **Operational numbers come from SQL; document numbers come with a citation.** "How much" questions about the operation (volume, SLA, CSAT for a week) go through SQL, the source of truth. Numbers that only live in the documents, such as targets, chatbot containment (46%) or the capacity projection (37.8 agents/day), are cited from the document with the source.
- **Swappable provider.** `LLM_PROVIDER=gemini` or `openai` in `.env`. The agent does not know either SDK.
- **MCP reusing the tools.** The MCP server reimplements nothing: it registers the agent's own classes, so the SQL safety rule is the same for the agent and for any MCP client.
- **Evaluation before the demo.** A question set with expected facts measures whether the agent is right, retrieves the right document and uses SQL when needed, including an out-of-scope question.

## Repository layout

```
knowledge/        # 8 operating documents of the support team (markdown)
data/             # KPI tables in Parquet (from cx-performance-analytics)
src/agent/        # config, llm (Gemini/OpenAI), ingest, tools, agent, scoring, mcp_server
eval/             # test questions, script and result
app.py            # Streamlit UI
tests/            # offline tests (SQL guardrails, grader, MCP server)
.github/workflows # CI: ruff + pytest on every push, no API key
```

## Stack

Python · Gemini API (google-genai) · OpenAI API · embeddings · function calling · DuckDB · MCP (official Python SDK) · Streamlit · pytest · ruff · GitHub Actions · uv.

## License and data

Code under [MIT](LICENSE). Documents and numbers are **fictional**, from the synthetic operation of the cx-performance-analytics project. No client data was used.

---

**Daniel Resende** · Analytics Engineer · [Portfolio](https://danielresende23.github.io/Portfolio) · [LinkedIn](https://www.linkedin.com/in/daniel-resend/)
