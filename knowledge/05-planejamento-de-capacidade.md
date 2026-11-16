# Planejamento de Capacidade (capacity)

## Método

1. **Forecast de volume diário** com Holt-Winters (sazonalidade semanal) mais o índice mensal do ano anterior, para capturar as temporadas de mudança (julho e dezembro). Semanas de incidente são tratadas antes do treino.
2. **Carga de trabalho** = volume previsto × (1 − contenção do bot) × AHT.
3. **Agentes necessários** = carga de trabalho ÷ (390 minutos × 82% × utilização-alvo de 85%).
4. Comparação com a escala atual por semana.

## Por que 85%

No histórico de 77 semanas, o SLA fica entre 93% e 94% com utilização de até 95% e cai para cerca de 82% acima disso. A meta de 85% deixa folga para picos.

## Plano para julho e agosto de 2026

- Erro do forecast no backtest de junho: **6,7% (MAPE)**.
- Julho: cerca de **40,6 agentes por dia** necessários contra **42,3** escalados. Margem curta por causa da temporada de mudanças.
- Agosto: cerca de **37,8 agentes por dia** necessários. Folga de aproximadamente 4 agentes por dia, que devem ir para qualidade e backoffice em vez de novas contratações.

## Revisão

O plano é revisto toda segunda-feira na weekly review, com o forecast atualizado.
