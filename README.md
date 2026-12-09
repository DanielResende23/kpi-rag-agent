# Agente de IA para Performance de Atendimento: RAG + SQL

🇧🇷 Português · [🇺🇸 English](README.en.md)

[![CI](https://github.com/DanielResende23/kpi-rag-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielResende23/kpi-rag-agent/actions/workflows/ci.yml)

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
    mcp[Servidor MCP<br/>Claude Desktop · Claude Code] -.->|mesmas ferramentas| rag
    mcp -.-> sql
```

1. **Ingestão** ([`ingest.py`](src/agent/ingest.py)): cada documento é dividido por seção `##`, e cada trecho leva o título do documento para continuar compreensível sozinho. Os embeddings ficam num Parquet.
2. **Busca** ([`tools.py`](src/agent/tools.py)): embedding da pergunta com tarefa de *query* e os 4 trechos mais próximos por similaridade de cosseno.
3. **SQL com guarda-corpos:** só aceita um `SELECT` (ou `WITH`). Bloqueia `DROP`, `DELETE`, `COPY`, `ATTACH`, `PRAGMA`, funções de arquivo (`read_*`, `glob`) e múltiplos comandos, e limita a resposta a 60 linhas. O banco é um DuckDB em memória que carrega as tabelas de KPI e, em seguida, desliga o acesso externo (`enable_external_access = false`) e trava a configuração: mesmo que uma consulta passe pelo filtro de palavras, o motor não lê nem grava arquivos locais (como o `.env`), e há testes que provam isso.
4. **Agente** ([`agent.py`](src/agent/agent.py)): loop de *function calling* com até 6 passos. O prompt de sistema obriga a usar as ferramentas, citar as fontes e dizer "não encontrei" em vez de inventar.
5. **Camada de provedor** ([`llm.py`](src/agent/llm.py)): a mesma interface (`embed`, `chat`) para Gemini e OpenAI, com novas tentativas e espera crescente em erros 429 e 5xx.
6. **Servidor MCP** ([`mcp_server.py`](src/agent/mcp_server.py)): as duas ferramentas do agente, `search_docs` e `run_sql`, também ficam disponíveis como servidor [MCP](https://modelcontextprotocol.io) (SDK oficial em Python, transporte stdio). Assim, qualquer cliente MCP, como o Claude Desktop ou o Claude Code, consulta a documentação e as tabelas de KPI com as mesmas classes e os mesmos guarda-corpos do agente: o `run_sql` do MCP passa pelo mesmo filtro e pelo mesmo DuckDB travado. A busca na documentação precisa de chave de API para gerar o embedding da pergunta (e de um índice gerado com chave); sem isso, `search_docs` devolve uma mensagem clara em vez de derrubar o servidor, e `run_sql` continua funcionando.

## Avaliação

15 perguntas com fatos esperados ([`eval/questions.yaml`](eval/questions.yaml)): 9 só de documentação, 4 só de número, 1 que pede os dois (q11: queda do CSAT pelo SQL e meta pelo documento) e 1 fora do escopo. Por isso as linhas abaixo contam 10 perguntas de documentação e 5 de número. O script ([`eval/run_eval.py`](eval/run_eval.py)) roda o agente de verdade e grava o resultado em [`eval/results.md`](eval/results.md), com o que faltou em cada resposta; o [`eval/results.csv`](eval/results.csv) guarda também a resposta completa e o SQL que o agente gerou em cada pergunta.

O avaliador ([`scoring.py`](src/agent/scoring.py)) é mais rígido do que uma busca por palavras-chave:

- **Números com tolerância.** Os valores esperados saem das tabelas de KPI e dos documentos, nunca das respostas. O avaliador lê os números da resposta em formato brasileiro ou americano (`8.389` = 8389, `74,2%` = 74,2), ignora datas (`06/04/2026` não vale como 6 ou 2026) e exige cada valor dentro da tolerância (ex.: SLA 74,2 ± 0,05).
- **"Não" não basta.** Na q02 (bot entra no SLA?), a resposta precisa dizer não **e** dar o motivo da definição (fora do denominador, sem resposta humana).
- **Fora do escopo explícito.** Na q15 (faturamento), a resposta precisa dizer que não encontrou a informação e não pode trazer nenhum valor em reais.

| Métrica | Resultado |
|---|---|
| Respostas com todos os fatos e números esperados | **15 de 15 (100%)** |
| Documento certo entre os 4 trechos recuperados | **10 de 10 (100%)** |
| Usou SQL quando a pergunta pedia número | **5 de 5 (100%)** |
| Pergunta fora do escopo ("faturamento de 2025") | Respondeu que não encontrou, sem inventar |
| Tempo médio por resposta | 7,3 s (Gemini 3.5 Flash Lite, plano gratuito) |

Com a checagem antiga, por palavras-chave, o resultado era 15 de 15. Quando a régua ficou mais rígida, as respostas salvas foram recalculadas (`--rescore`, sem chamar a API) e a nota caiu para **14 de 15**: a q11 pergunta *quanto* o CSAT caiu, e a resposta trazia o nível (76,2%) e a meta (82%), mas não a queda em si (−6,7 p.p. contra a semana anterior, que está em `csat_pct_wow_pp`). Antes, a q11 passava porque bastava o texto conter "76". A correção foi no agente, não na régua nem na pergunta: o prompt de sistema e a descrição do `run_sql` passaram a pedir que, em perguntas de quanto um indicador subiu ou caiu, o agente consulte as colunas de variação semanal (ou calcule a diferença) e diga a variação em p.p. junto do valor do período e do anterior. Numa nova rodada completa com o modelo, o resultado foi **15 de 15**; na q11, a resposta agora traz 76,2%, a queda de 6,6 p.p. contra 82,9% na semana anterior (dentro da tolerância de ±0,1 em relação a 6,7) e a meta de 82%. Um teste garante que as respostas salvas, avaliadas com as regras atuais, continuam dando esse resultado.

Na primeira rodada, o avaliador também marcou como erro a resposta "46,0%" quando o esperado era "46%". Comparar números, e não texto, resolve isso de vez.

| Pergunta de causa: busca no post-mortem | Pergunta de número: consulta SQL |
|---|---|
| ![Resposta com fonte](docs/img/01-chat-causa.png) | ![Resposta com SQL](docs/img/02-chat-sql.png) |

## Decisões

- **RAG sem framework.** São cerca de 200 linhas de Python em vez de LangChain: cada passo (fragmentação, busca, ferramentas, loop) fica visível e testável, que é o que importa para explicar e depurar.
- **Fragmentação por seção.** A documentação já tem estrutura (`##`). Dividir por seção mantém regra e contexto juntos, e o título repetido em cada trecho evita trechos órfãos.
- **Número operacional vem do SQL; número de documento vem com citação.** Perguntas sobre "quanto foi" na operação (volume, SLA, CSAT de uma semana) passam pelo SQL, que é a fonte de verdade. Números que só existem nos documentos, como metas, a contenção do chatbot (46%) ou a projeção de capacidade (37,8 agentes/dia), são citados do documento com a fonte.
- **Provedor trocável.** `LLM_PROVIDER=gemini` ou `openai` no `.env`. O agente não conhece o SDK de nenhum dos dois.
- **MCP reaproveitando as ferramentas.** O servidor MCP não reimplementa nada: registra as mesmas classes do agente, então a regra de segurança do SQL vale igual para o agente e para qualquer cliente MCP.
- **Avaliação antes de demo.** Um conjunto de perguntas com fatos esperados mede se o agente acerta, busca o documento certo e usa SQL quando precisa, inclusive numa pergunta fora do escopo.

## Estrutura do repositório

```
knowledge/        # 8 documentos da operação de atendimento (markdown)
data/             # tabelas de KPI em Parquet (vindas do cx-performance-analytics)
src/agent/        # config, llm (Gemini/OpenAI), ingest, tools, agent, scoring, mcp_server
eval/             # perguntas de teste, script e resultado
app.py            # interface Streamlit
tests/            # testes offline (guarda-corpos do SQL, avaliador, servidor MCP)
.github/workflows # CI: ruff + pytest a cada push, sem chave de API
```

## Stack

Python · Gemini API (google-genai) · OpenAI API · embeddings · function calling · DuckDB · MCP (SDK oficial em Python) · Streamlit · pytest · ruff · GitHub Actions · uv.

## Licença e dados

Código sob [MIT](LICENSE). Documentos e números são **fictícios**, da operação sintética do projeto cx-performance-analytics. Nenhum dado de cliente foi usado.

---

**Daniel Resende** · Analytics Engineer · [Portfólio](https://danielresende23.github.io/Portfolio) · [LinkedIn](https://www.linkedin.com/in/daniel-resend/)
