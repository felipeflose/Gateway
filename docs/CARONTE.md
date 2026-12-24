# ⛵ Caronte — o barqueiro dos erros

Todo erro que vai para o Tártaro atravessa com ele (`gateway/caronte.py`, chamado dentro de
`tartaro.registrar_erro`) e paga duas moedas:

1. **Quem** pediu ou fez: o agente (`tartaro_erros.solicitante`).
2. **O quê**: a ação pedida (`acao_origem`).

Com as duas ele grava `explicacao`. Sem elas o erro entra do mesmo jeito, mas fica **na margem** (`explicacao`
vazia). A ronda cobra de novo quem está lá; o que sobra aparece em `devedores`, por origem, para pagar na fonte.

Ele não muda `agente` (quem responde pelo conserto) nem a identidade do erro.

Quem quiser pagar direto passa `solicitante=` e `acao_origem=` ao registrar. Parceiro N2: Érebo.
