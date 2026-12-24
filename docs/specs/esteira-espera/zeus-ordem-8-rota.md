# Rota da fila passa pela porta (24/12/2026)

**Depois de:** `zeus-ordem-7-porta.md`

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Rota da fila passa pela porta
**Arquivos:** gateway/main.py, tests/test_zeus_porta_rota.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_porta.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_porta_rota.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-8-rota-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_porta_rota.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_porta_rota.py'],capture_output=True,text=True).stdout.strip()!='1540a81173709a8b8491225659bdad482e67833f'))"`
**Nível:** pleno
**O QUE:** Em `_ai_submit`, pedido de app passa pela porta do Zeus antes de entrar na fila.
**ASSINATURA:** `_ai_submit(a, kind, body)` não muda.
**EXEMPLOS:**
- app negada → `QueueDenied` (a rota já devolve 403) e nada entra na fila
- `admin` → entra direto, como hoje
**CASOS-LIMITE:** pedido repetido por `client_ref` já respondido não pergunta de novo (a porta fica depois desse trecho)
**PASSOS:**
1. Faça só esta troca:
=== EDITAR gateway/main.py ===
<<<<
    t = _q().submit(a, kind=kind, model=modelo_req, payload=payload, category=body.get("category"),
====
    if not a.get("admin"):
        from . import zeus_porta
        zeus_porta.passa(a["name"], body.get("category"), body.get("acao"))
    t = _q().submit(a, kind=kind, model=modelo_req, payload=payload, category=body.get("category"),
>>>>
=== fim ===
**NÃO FAÇA:** não mexa em outra função de `main.py`.
