# Fase 12: estado é ação no Ômega; Tártaro sem replay automático

Regra das duas telas: só se move o que o log ou a fila dizem que aconteceu. Parado é informação.

## Ômega (`omega_cena.js`)
Leituras a cada 1 s: `/v1/ai/status`, `/v1/atlas/delegacoes?limit=100`, `/v1/tartaro/erros?limit=60`. A diferença entre duas leituras vira ação no quadro seguinte. A primeira leitura, ou a volta depois de 10 s fora, não é novidade.

| Estado | Fonte | Sinal |
|---|---|---|
| Na IA | `active` e `expressas` em execução | inclina 4 graus, aura 1 Hz com +12 px, anel girando, feixe ao centro com luzes a 120 px/s, segundos contando |
| Trabalhando fora da IA | etapa do guardião | igual, sem feixe |
| Delegando | delegação nova, ou que passou a `em_andamento` | pulso em 800 ms com rastro e seta, título junto, N2 acende |
| Vigiando | etapa | anel 1,00 a 1,06 em 0,4 Hz e cone girando |
| Ocioso | etapa | saturação 60%, respiração lenta, zzz depois de 5 min |
| Erro | erro novo no log, ou estado que virou erro | tremor de 3 px por 300 ms, anel vermelho pulsa 2 vezes, brasa até o Tártaro |
| Fila | `queue` | uma luz por tarefa em volta do centro; a velocidade cresce com a espera, com teto |

- Caso aberto parado no N2 fica com seta e placa roxa, sem pulso: o pulso em laço saiu.
- Cada agente tem uma fração de ciclo própria. As marcas pessoais (balança, asas etc.) saíram do Ômega para os sinais da legenda serem lidos; seguem no Olimpo e no Panteão.
- O selo cai em 5 s sem resposta.

## Tártaro (`tartaro_vivo.js`)
- Vilão solto só com `andamento` no `/v1/admin/hercules`. Acabou o trabalho, acabam os golpes: a tela mostra o resultado gravado e devolve o vilão ao nicho.
- Sem trabalho: Hércules em pé, clava baixa, respiração mínima; todos nos nichos; sem plateia; "nenhum trabalho agora" com a hora da última resposta.
- Replay só no botão "Rever última luta": passa uma vez, identificado como replay. Trabalho real que entra interrompe o replay.
- Sem resposta por 5 s, a tela diz isso e ninguém luta.
