# Definição dos KPIs de Atendimento

Documento oficial do time de Performance de Atendimento da Lar Digital. Cada KPI tem uma definição única, calculada no SQL a partir das tabelas `kpi_daily` e `kpi_weekly`.

## SLA de primeira resposta

Percentual de contatos atendidos por pessoas que receberam a primeira resposta dentro da meta do canal.

- Telefone: 2 minutos
- Chat: 5 minutos
- WhatsApp: 15 minutos
- E-mail: 8 horas (480 minutos)

Contatos resolvidos pelo chatbot não entram no denominador do SLA, porque não têm resposta humana. A meta corporativa de SLA é **90%**.

## Taxa de contato

Contatos por 1.000 contratos ativos por dia. É o KPI que separa o crescimento natural da base (mais contratos, mais contatos) de um problema real de produto ou processo. Valores acima de 10 por 1.000 contratos por dia pedem investigação.

## AHT (tempo médio de atendimento)

Minutos de atendimento por contato humano, somando conversa e trabalho pós-atendimento. O AHT médio da operação fica em torno de 11 minutos.

## Utilização

Carga de trabalho dividida pela capacidade produtiva da escala. A capacidade de um agente é 6,5 horas por dia vezes 82% de tempo produtivo (descontando pausas, treinamento e reuniões). Utilização acima de 95% faz o backlog crescer e quebra o SLA; a meta de planejamento é 85%.

## CSAT

Percentual de notas 4 e 5 na pesquisa enviada após o atendimento (escala de 1 a 5). A meta é **82%**. Cerca de um quarto dos contatos humanos responde à pesquisa.

## Reabertura

Percentual de contatos que voltam pelo mesmo problema. Acima de 7,5% indica resolução incompleta, principalmente em Manutenção / reparo.

## Contenção do bot

Percentual de contatos resolvidos pelo chatbot sem passar por um atendente.

## Regras de cálculo

- Indicadores semanais são recalculados a partir das somas da semana. Nunca se faz média de taxas diárias.
- A semana começa na segunda-feira.
- Semanas incompletas não entram nas comparações.
