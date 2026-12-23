# Fase 10: vida nas outras telas

Só front-end. Nenhuma rota, banco, fila ou regra mudou.

| Tela | Regra |
|---|---|
| Todas | O selo mostra a hora da última resposta do servidor (não o relógio da máquina) e vira "Sem resposta" após 25 s. Ao trocar de tela, a anterior sai na hora e blocos de mármore seguram o lugar |
| Ômega | N1 (guardiões) no anel interno e N2 (parceiros) no externo, com rótulo e legenda. Caso aberto: linha cheia, seta e quantidade. Em andamento: pulso rápido. Quem não tem retrato é placa de texto. Íris só na faixa; Talos só entre os semideuses. Texto de 11 px para cima |
| Estado | Trabalhando: aura e gesto. Vigiando: anel que pulsa. Ocioso: respiração lenta. Erro: tremor. Pausado: parado e sem cor. Com "reduzir movimento", tudo fica parado |
| Olimpo | As figuras da imagem se movem no lugar; Felipe nunca é redesenhado nem mexido. Égide e Deméter não estão na imagem e só aparecem nos medalhões. Suposição: a mulher de louros é Mnemosine e a de capuz é Nêmesis |
| Panteão | 7 + 6 nichos sem sobreposição, nome escuro no mármore, estado inteiro, Égide enquadrada no rosto |
| Conversar | Salão próprio com os 13 rostos; quem o Olimpo acionou por último fica aceso. Emoji das respostas não é exibido |
| Fila | Prometeu sai da forja quando está na fila ou na máquina. Tabelas em Registros |
| Apps | Farol: aceso com `running` verdadeiro, meia-luz sem processo declarado, apagado quando a app para |

## Leitura
`/v1/ai/status`, `/v1/audit` e `/v1/overview` a cada 2 s; `/v1/admin/semideuses` a cada 5 s; `/v1/panteao/{id}` um guardião por vez (volta de uns 20 s). `/v1/admin/panteao`, pesado, continua a cada 120 s.
