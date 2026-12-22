# Zeus com o Haiku, parte 1: liberar o Zeus na fila (22/12/2026)

O Haiku julga, pela necessidade, o pedido de prioridade que um agente faz ao Zeus (Felipe, 22/12/2026: "use o haiku
para essas aprovações, leve com base a necessidade, precisamos ser muito rápidos"). Vai pela pista expressa da fila,
só pela assinatura, e divide com o Odisseu o teto de 600 chamadas por dia.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `QUEM` com o Zeus
**Arquivos:** gateway/claude_fila.py, tests/test_zeus_haiku_liberado.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_haiku_liberado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-haiku-1-liberar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_haiku_liberado.py','tests/test_odisseu_haiku.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_haiku_liberado.py'],capture_output=True,text=True).stdout.strip()!='7e7346eedfa8a126e7794117f873e4df8c001157'))"`
**Nível:** junior
**O QUE:** Uma troca em `gateway/claude_fila.py` (só EDITAR): o Zeus também pode pedir o Claude na fila.
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- `submit(..., model="claude/haiku", caller="zeus")` → roda
- `submit(..., model="claude/haiku", caller="atlas")` → `QueueDenied`, como hoje
**CASOS-LIMITE:** nenhum
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/claude_fila.py ===
<<<<
QUEM = ("odisseu",)                # quem a fila deixa pedir
====
QUEM = ("odisseu", "zeus")         # quem a fila deixa pedir
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
