# 🚪 Jano — porteiro da prod

Deus romano das portas e passagens. Leva a mudança do ramo para o `qa` e, se o QA ficar saudável, para a `main`.
A regra é fixa (gateway/promover.py), sem IA decidindo. Parceira N2: Hécate. Lei: docs/LEI_AMBIENTES.md.

A esteira (`~/sdlc`) vai pelo mesmo caminho: ramo `sdlc:quem/pedido` (abrir com `jano_ramo`, entregar com `pedir`).
O QA importa a cópia `~/sdlc-qa`; só entra na main do `~/sdlc` se as suítes da esteira e do Gateway passarem lá.

Ligar e desligar: arquivo `data/jano/ativo`. Histórico: `data/jano/historico.jsonl`.
