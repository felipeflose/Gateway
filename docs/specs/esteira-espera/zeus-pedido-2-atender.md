# Zeus atende pedido, parte 2: o Zeus atende na fila (22/12/2026)

**Espera:** só vai para a caixa depois que `zeus-pedido-1-guardar.md` for aplicada.
O agente pede, com motivo, e o Zeus dá prioridade na fila de IA (Felipe, 22/12/2026: "Zeus precisa dar prioridade
quando um agente pede"). Hoje o Zeus só olha o placar do Sócrates e do Tártaro; o pedido feito no Olimpo às 19:52 de
22/12 ficou sem resposta dele. O pedido sobe ao 1 (o 0 continua do operador e do roteiro), vale 6 h e respeita os freios.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `zeus.ajustar` olha o pedido do agente
**Arquivos:** gateway/zeus.py, tests/test_zeus_atende.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_atende.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-pedido-2-atender-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_atende.py','tests/test_zeus.py','tests/test_zeus_pedido.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_atende.py'],capture_output=True,text=True).stdout.strip()!='8af39c4148a9618c7dce4973fe63b9e1ebbc4b8e'))"`
**Nível:** junior
**O QUE:** Três trocas em `gateway/zeus.py` (só EDITAR): quem tem pedido vigente vai para a prioridade 1, com os freios de hoje.
**ASSINATURA:** nenhuma função nova; `ajustar(app, category, caller, prio)` não muda
**EXEMPLOS:**
- pedido vigente do `prometeu`, tarefa dele com prioridade 5 → `1`, e o motivo começa com `pediu prioridade: `
- sem pedido e fora do placar → `(5, None)`, como hoje
**CASOS-LIMITE:** prioridade 0 → fica 0; metade das tarefas falhando ou 2 já esperando → não sobe e o motivo explica
**PASSOS:** responda com estes três blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/zeus.py ===
<<<<
from . import db

LABEL_IRIS_PRIORIDADE = "iris/prioridade-total"
====
from . import db, zeus_pedido

LABEL_IRIS_PRIORIDADE = "iris/prioridade-total"
>>>>
=== fim ===
=== EDITAR gateway/zeus.py ===
<<<<
    info = placar().get(agente)
    if not info:
        return prio, None
====
    info = placar().get(agente)
    pedido = zeus_pedido.vigente(agente)
    if not info and not pedido:
        return prio, None
    info = info or {"reclamacoes": 0, "erros": 0, "sobe": 0, "freado": False, "falhas": None}
>>>>
=== fim ===
=== EDITAR gateway/zeus.py ===
<<<<
    motivo = (f"{info['reclamacoes']} reclamações do Sócrates e {info['erros']} pontos de erro no Tártaro")
    if info["freado"]:
        motivo += f"; não adiantou porque {info['falhas']} tarefas recentes falharam"
    elif info["sobe"] and nova == prio and esperando >= NA_FILA:
====
    motivo = (f"{info['reclamacoes']} reclamações do Sócrates e {info['erros']} pontos de erro no Tártaro")
    if pedido:                                 # o agente pediu (Felipe, 22/12/2026): vai ao 1, com os mesmos freios
        motivo = f"pediu prioridade: {pedido['motivo'][:200]}; {motivo}"
        if not info["freado"] and esperando < NA_FILA:
            nova = min(nova, 1)
    if info["freado"]:
        motivo += f"; não adiantou porque {info['falhas']} tarefas recentes falharam"
    elif (info["sobe"] or pedido) and nova == prio and esperando >= NA_FILA:
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não mexa em `decidir`; não escreva o arquivo de teste.
