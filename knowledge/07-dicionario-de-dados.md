# Dicionário de dados disponível para consulta

O assistente pode consultar três tabelas de KPI, todas com grão semanal (semana começa na segunda-feira, coluna `week_start`).

## kpi_weekly (uma linha por semana)

| Coluna | Significado |
|---|---|
| week_start | Primeiro dia da semana (segunda-feira) |
| active_contracts | Média de contratos ativos na semana |
| contacts | Total de contatos (humanos + bot) |
| bot_contained | Contatos resolvidos pelo chatbot |
| human_contacts | Contatos atendidos por pessoas |
| met_sla_contacts | Contatos humanos dentro da meta de 1ª resposta |
| workload_minutes | Minutos de atendimento humano |
| capacity_minutes | Capacidade produtiva da escala |
| contact_rate_per_1k_day | Contatos por 1.000 contratos por dia |
| sla_pct | SLA de 1ª resposta (0 a 1) |
| aht_minutes | Tempo médio de atendimento |
| utilization | Utilização (0 a 1) |
| reopen_pct | Reabertura (0 a 1) |
| csat_pct | CSAT, % de notas 4 e 5 (0 a 1) |
| bot_containment_pct | Contenção do bot (0 a 1) |
| contacts_wow | Variação de contatos contra a semana anterior |
| sla_pct_wow_pp | Variação do SLA contra a semana anterior (em fração; 0,05 = 5 pp) |
| csat_pct_wow_pp | Variação do CSAT contra a semana anterior |

## kpi_weekly_reason (semana × motivo)

Colunas: `week_start`, `contact_reason`, `contacts`, `sla_pct`. Motivos: Pagamento / boleto, Manutenção / reparo, Acesso ao app, Contrato / renovação, Vistoria, Rescisão.

## kpi_weekly_channel (semana × canal)

Colunas: `week_start`, `channel`, `human_contacts`, `frt_p50_minutes`, `frt_p90_minutes`, `sla_pct`. Canais: Chat, WhatsApp, Telefone, E-mail.

Os dados vão de janeiro de 2025 a junho de 2026.
