# Fase 15: a mesma régua em todas as telas

Correções pedidas pelo Felipe depois de julgar a fase 14 em produção. Só front-end.

## Régua do estado (`assinaturas.js`)
Saiu do Ômega e virou uma função só, usada por Ômega, Olimpo, Semideuses, Panteão e Apps.

| estado | o que se vê |
|---|---|
| trabalhando, questionando | aura que pulsa, anel que gira, instrumento do agente, gesto |
| na IA | o mesmo, com feixe e luzes a 120 px/s |
| vigiando | cone que varre, anel que respira |
| na fila | tracejado e uma luz em órbita por tarefa |
| erro | vermelho que bate e tremor |
| ocioso | só respira; "z" depois de 5 min |
| pausado, sem dados | pedra, sem luz |

- `sinalDoEstado`, `feixeDeLuz`, `nichoVivo` (nicho em arco, com luzes correndo pela moldura) e `livraRosto` (nenhuma luz cobre rosto; o Felipe fica fora de tudo).
- **Olimpo**: a régua vale sobre cada figura da imagem e sobre o medalhão dela. Égide e Deméter não posaram: nelas, só o medalhão. Os anéis dos medalhões estavam 26 px abaixo do lugar; corrigido.
- **Panteão**: o canvas procurava medalhões que não existem mais nos nichos e não desenhava nada; corrigido.

## Apps
- O friso do Argos (pacote Remotion) sai da tela. No lugar, Argos no nicho e um farol por app, no canvas.
- Farol, etiqueta e rodapé saem da mesma leitura, `/v1/overview`. O Argos conta só as apps que monitora (`gateway/argos.py` tira as desligadas de propósito); o rodapé conta todas as que têm processo declarado. Eram duas contas.
- O Quíron não está em `/v1/overview`: não vira farol, só um link no rodapé.

## Nenhuma tela vazia
- Olimpo, Semideuses, Panteão, Tártaro, Apps, Fila e Conversar desenham a cena antes da primeira resposta, como o Ômega. Número que não chegou é brilho, nunca zero.
- As outras abas abrem com o guardião delas em mármore e o nome.
- Leitura que falha não apaga a tela: faixa com o motivo e nova tentativa em 10 s (`telaFalhou`).
