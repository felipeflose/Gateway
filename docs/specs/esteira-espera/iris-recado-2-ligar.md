# O Zeus usa o recado antes do WhatsApp (24/12/2026)

**Depois de:** `iris-recado-1-criar.md` e `zeus-delega-2-ligar.md`

Felipe (24/12/2026): o Zeus chama a Íris em vez do WhatsApp. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Recado primeiro, WhatsApp só se falhar
**Arquivos:** gateway/zeus_ordem.py, tests/test_zeus_ordem.py (vem do git; não escreva)
**Aceite:** `test -f gateway/iris_recado.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_ordem.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/iris-recado-2-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_ordem.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_ordem.py'],capture_output=True,text=True).stdout.strip()!='e2162e896fb97fa9d1065cd551000fb2ceebbda9'))"`
**Nível:** pleno
**O QUE:** Em `perguntar`, o aviso por WhatsApp só sai se o recado para a Íris não puder ser criado.
**ASSINATURA:** `perguntar(agente, pergunta)` não muda.
**EXEMPLOS:**
- `iris_recado.chamar(agente, pergunta)` devolve `"KAN-1"` → nenhum WhatsApp
**CASOS-LIMITE:** `chamar` devolve `None` → o `whatsapp.notify_admin` de hoje
**PASSOS:**
1. Importe `from . import iris_recado` dentro do `if` do `NAO SEI`.
2. Ponha a chamada `whatsapp.notify_admin(...)` que já existe dentro de `if not iris_recado.chamar(agente, pergunta):`, sem mudar os argumentos.
**NÃO FAÇA:** não mude o texto do aviso, nem `PROMPT`.
