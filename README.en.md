# AI agent for Customer Support performance: RAG + SQL

[🇧🇷 Português](README.md) · 🇺🇸 English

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

1. **Ingestion** ([`ingest.py`](src/agent/ingest.py)): each document is split by `##` section and every chunk carries the document title so it stands alone. Embeddings are stored in Parquet.
2. **Retrieval** ([`tools.py`](src/agent/tools.py)): the question is embedded as a *query* and the 4 closest chunks are picked by cosine similarity.
3. **SQL with guardrails:** only one `SELECT` (or `WITH`) is accepted. `DROP`, `DELETE`, `COPY`, `ATTACH`, `PRAGMA`, file functions (`read_*`, `glob`) and multiple statements are blocked, and results are capped at 60 rows. The database is an in-memory DuckDB that loads the KPI tables and then turns off external access (`enable_external_access = false`) and locks its configuration: even if a query gets past the keyword filter, the engine cannot read or write local files (such as `.env`), and tests prove it.
4. **Agent** ([`agent.py`](src/agent/agent.py)): a function calling loop of up to 6 steps. The system prompt forces tool use, source citations, and "not found" instead of guessing.
5. **Provider layer** ([`llm.py`](src/agent/llm.py)): the same interface (`embed`, `chat`) for Gemini and OpenAI, with retries and growing waits on 429 and 5xx errors.

## Evaluation

15 questions with expected facts ([`eval/questions.yaml`](eval/questions.yaml)): 9 docs-only, 4 number-only, 1 that needs both (q11: CSAT drop from SQL and the target from the docs) and 1 out of scope. That is why the rows below count 10 docs questions and 5 number questions. The script ([`eval/run_eval.py`](eval/run_eval.py)) runs the real agent and saves the result to [`eval/results.md`](eval/results.md).

| Metric | Result |
|---|---|
| Answers with every expected fact | **15 of 15 (100%)** |
| Right document among the 4 retrieved chunks | **10 of 10 (100%)** |
| Used SQL when the question needed a number | **5 of 5 (100%)** |
| Out-of-scope question ("2025 revenue") | Said it found nothing, no guessing |
| Average time per answer | 5.0 s (Gemini 3.5 Flash Lite, free tier) |

In the first run the grader flagged "46,0%" as wrong when "46%" was expected. Matching now normalizes numbers (`46,0%` = `46%`, `8,389` = `8.389`), and `--rescore` grades the saved answers again without new API calls.

| Cause question: post-mortem retrieval | Number question: SQL query |
|---|---|
| ![Answer with source](docs/img/01-chat-causa.png) | ![Answer with SQL](docs/img/02-chat-sql.png) |

## Decisions

- **RAG without a framework.** About 200 lines of Python instead of LangChain: every step (chunking, retrieval, tools, loop) is visible and testable, which is what matters to explain and debug it.
- **Chunking by section.** The docs already have structure (`##`). Splitting by section keeps a rule and its context together, and repeating the title avoids orphan chunks.
- **Operational numbers come from SQL; document numbers come with a citation.** "How much" questions about the operation (volume, SLA, CSAT for a week) go through SQL, the source of truth. Numbers that only live in the documents, such as targets, chatbot containment (46%) or the capacity projection (37.8 agents/day), are cited from the document with the source.
- **Swappable provider.** `LLM_PROVIDER=gemini` or `openai` in `.env`. The agent does not know either SDK.
- **Evaluation before the demo.** A question set with expected facts measures whether the agent is right, retrieves the right document and uses SQL when needed, including an out-of-scope question.

## How to reproduce

**Prerequisites:** [uv](https://docs.astral.sh/uv/) and a [Gemini](https://aistudio.google.com/apikey) key (free tier) or an OpenAI key.

```bash
git clone https://github.com/DanielResende23/kpi-rag-agent.git
cd kpi-rag-agent
uv sync
cp .env.example .env               # fill GEMINI_API_KEY (or OPENAI_API_KEY and LLM_PROVIDER=openai)
uv run python -m agent.ingest      # index the docs
uv run python -m agent.agent "Why did SLA drop in April 2026?"
uv run python eval/run_eval.py     # 15-question evaluation
uv run streamlit run app.py        # chat UI
uv run pytest                      # offline tests (chunking and SQL guardrails)
```

## Stack

Python · Gemini API (google-genai) · OpenAI API · embeddings · function calling · DuckDB · Streamlit · pytest · uv.

## License and data

Code under [MIT](LICENSE). Documents and numbers are **fictional**, from the synthetic operation of the cx-performance-analytics project. No client data was used.

---

**Daniel Resende** · Analytics Engineer · [Portfolio](https://danielresende23.github.io/Portfolio) · [LinkedIn](https://www.linkedin.com/in/daniel-resend/)
