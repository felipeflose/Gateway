# Zeus atende pedido, parte 2: o Zeus atende na fila (22/12/2026)

**Espera:** só vai para a caixa depois que `zeus-pedido-1-guardar.md` for aplicada.
O agente pede, com motivo, e o Zeus dá prioridade na fila de IA (Felipe, 22/12/2026: "Zeus precisa dar prioridade
quando um agente pede"). Hoje o Zeus só olha o placar do Sócrates e do Tártaro; o pedido feito no Olimpo às 19:52 de
22/12 ficou sem resposta dele. Pedido aprovado é prioridade máxima: vai ao -1, na frente até do 0, sem freio, por 6 h (Felipe, 22/12/2026: "esses
pedidos são prioridade máxima, passa por tudo").
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `zeus.ajustar` olha o pedido do agente
**Arquivos:** gateway/zeus.py, tests/test_zeus_atende.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_atende.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-pedido-2-atender-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_atende.py','tests/test_zeus.py','tests/test_zeus_pedido.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_atende.py'],capture_output=True,text=True).stdout.strip()!='9ffb66d8d67e38574ae959635ef1ce05fbd1d7bc'))"`
**Nível:** junior
**O QUE:** Três trocas em `gateway/zeus.py` (só EDITAR): quem tem pedido vigente vai para a prioridade -1, na frente de todos.
**ASSINATURA:** nenhuma função nova; `ajustar(app, category, caller, prio)` não muda
**EXEMPLOS:**
- pedido vigente do `prometeu`, tarefa dele com qualquer prioridade → `-1`, e o motivo começa com `pediu prioridade: `
- sem pedido e fora do placar → `(5, None)`, como hoje
**CASOS-LIMITE:** os freios (metade falhando, 2 esperando) não valem para quem tem pedido vigente; sem pedido, tudo como hoje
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
    pedido = zeus_pedido.vigente(agente)
    if pedido:       # o agente pediu e foi aprovado (Felipe, 22/12/2026): prioridade máxima, passa por todos
        return PEDIDO, {"agente": agente, "antes": prio, "depois": PEDIDO,
                        "motivo": f"pediu prioridade: {pedido['motivo'][:200]}"}
    info = placar().get(agente)
    if not info:
        return prio, None
>>>>
=== fim ===
=== EDITAR gateway/zeus.py ===
<<<<
NA_FILA = 2        # tarefas já esperando a partir das quais o Zeus não adianta mais
====
NA_FILA = 2        # tarefas já esperando a partir das quais o Zeus não adianta mais
PEDIDO = -1        # quem pediu e foi aprovado: na frente até do 0
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não mexa em `decidir`; não escreva o arquivo de teste.
