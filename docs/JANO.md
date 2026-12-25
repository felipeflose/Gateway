# 🚪 Jano — porteiro da prod

Deus romano das portas e passagens. Leva a mudança do ramo para o `qa` e, se o QA ficar saudável, para a `main`.
A regra é fixa (gateway/promover.py), sem IA decidindo. Parceira N2: Hécate. Lei: docs/LEI_AMBIENTES.md.

A esteira (`~/sdlc`) vai pelo mesmo caminho: ramo `sdlc:quem/pedido` (abrir com `jano_ramo`, entregar com `pedir`).
O QA importa a cópia `~/sdlc-qa`; só entra na main do `~/sdlc` se as suítes da esteira e do Gateway passarem lá.

Ligar e desligar: arquivo `data/jano/ativo`. Histórico: `data/jano/historico.jsonl`.

**Leva do QA (Felipe, 24/12/2026):** card só é promovido se já estava na fila quando o Limentino abriu o QA
(a cada 2 h); o que ficar pronto depois espera a próxima. Ramo sem card passa direto. Com pressa: `entregar <ramo>`.

**Janela de subida (Felipe, 25/12/2026):** o Jano só leva a fila nos primeiros 15 min de cada hora cheia. Esteira e
Atlas só começam o que cabe antes da próxima (p90 das últimas rodadas); o que já começou termina antes do reinício,
que pausa a fila de IA para não começar tarefa nova. Ajuste: `JANELA_INTERVALO_S`, `JANELA_LARGURA_S` (0 desliga).
