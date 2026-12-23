# Métricas de processo: mais 100 por agente (22/12/2026)

Pedido do Felipe: "mais 100 métricas para cada agente, todas com conexão operacional, ligadas a performance e controle de
processo". São 28 agentes, 10 processos por agente e 10 indicadores por processo: 2.800 métricas. Todas saem de linha real
do `gateway_db`; nenhuma confere se um arquivo ou uma função existe.

## Como funciona
- Catálogo: `config/processos.json` (fontes, processos de cada agente e o que conta como acerto, falha e aberto).
- Processo com começo e fim: ritmo, controle, acerto, tendência, repetição, vazão, estoque, idade, mediana e 95%.
- Processo de eventos: os cinco primeiros, mais falhas seguidas, dias parados, silêncio, concentração e último acerto.
- `controle` é o limite de 3 sigmas: o dia comparado com os 14 anteriores.
- Nota do agente = verdes ÷ (verdes + vermelhas). Cinza é "sem dado" e não entra na nota.
- `menos_e_bom`: em erro, delegação, ocorrência e cobrança, cair não é problema.
- Consequência: um alerta por agente no Tártaro quando a nota fica abaixo de 50, no máximo 3 novos por hora. Fecha
  sozinho com 70. Não abre delegação.

## Decisões
- **Fora das tabelas de maturidade, do Ômega e do Sócrates.** Ele já faz cerca de 80 mil perguntas por semana.
- **Medição de hora em hora**, contada pela última foto, porque o Gateway reinicia muitas vezes por dia.
- Processos podem aparecer em mais de um agente (a fila de IA interessa a Cérbero, Zeus e Olimpo). O número é o mesmo.

## Ensaio com o banco real (22/12/2026, só leitura)
1.259 verdes, 692 vermelhas e 849 sem dado (30%), em 3 a 29 segundos e 106 MB. Piores notas: Tártaro 42,5, Conselho N2 50,7,
Talos 51,4. Mais cinza: Talos 63, Dédalo 60 e Pégaso 50, porque quase não há registro desses processos.
As metas são iguais para todos (90% de acerto, 24 h de mediana, 2 dias de fila) e devem ser revistas após 2 semanas.

## Ordem das partes
Na caixa: 1 (contas) e 8 (tela). Na espera, cada uma sai sozinha quando a anterior entra no main (linha `**Depois de:**`):
1 → 2 e 3 → 4 → 5 e 6 → 7; 8 → 9; 7 e 9 → 10.
