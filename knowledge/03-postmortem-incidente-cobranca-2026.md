# Post-mortem: incidente do novo fluxo de cobrança (março e abril de 2026)

## Resumo

Entre 16/03/2026 e 12/04/2026, os contatos de **Pagamento / boleto** de **inquilinos com contrato de menos de 6 meses** subiram cerca de **361%**, de 333 para 1.535 por semana. O volume extra passou da capacidade da operação: na semana de 06/04, a utilização chegou a 100%, o **SLA de primeira resposta caiu para 74,2%** e o **CSAT para 76,2%**.

## Linha do tempo

- **16/03:** lançamento do novo fluxo de cobrança, com boleto gerado em outra data e novo layout no app.
- **16/03 a 29/03:** aumento gradual dos contatos sobre o boleto. Utilização entre 91% e 93%.
- **30/03 a 12/04:** backlog acumulado, utilização acima de 98% e SLA abaixo da meta em todos os canais.
- **13/04:** produto corrige a comunicação (e-mail e push antes do vencimento) e o volume volta ao normal na mesma semana.

## Causa raiz

Inquilinos com contrato novo receberam o primeiro boleto no fluxo novo, sem aviso da mudança de data. A decomposição por motivo, segmento e idade do contrato mostrou que esse grupo explica praticamente todo o aumento de contatos. Os outros motivos ficaram estáveis.

## Ações

1. Comunicação de mudanças de cobrança com 7 dias de antecedência (dono: PM de Pagamentos).
2. Alerta diário quando a taxa de contato de Pagamento passar de 3,5 por 1.000 contratos (dono: Performance de Atendimento).
3. Antecipação do chatbot de 2ª via de boleto, lançado em 04/05/2026 (dono: squad de canais digitais).
4. Regra de escala: utilização acima de 95% por 3 dias aciona horas extras automaticamente.

## Aprendizado

Mudanças de produto que afetam pagamento precisam de previsão de impacto no atendimento antes do lançamento.
