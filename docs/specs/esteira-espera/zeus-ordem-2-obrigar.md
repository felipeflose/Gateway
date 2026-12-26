# Zeus manda, parte 2: todo agente pergunta (24/12/2026)

**Depois de:** `zeus-ordem-1-perguntar.md` e `zeus-ordem-5-ligar.md`

Felipe (24/12/2026): o Zeus decide tudo. Todo pedido de IA do Panteão pergunta a ele antes de entrar na fila.

## Tarefas

### T1 — `pedir_llm` pergunta antes
**Arquivos:** gateway/panteao.py, tests/test_zeus_ordem_obriga.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_ordem.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_ordem_obriga.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-2-obrigar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_ordem_obriga.py','tests/test_zeus_haiku.py','tests/test_panteao.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_ordem_obriga.py'],capture_output=True,text=True).stdout.strip()!='029dcd7493464e25dfa86a14a2c0ce3b5398f29e'))"`
**Nível:** pleno
**O QUE:** Em `pedir_llm`, perguntar ao Zeus antes de montar o pedido: negado não entra na fila; aprovado leva a ordem no texto.
**ASSINATURA:** `pedir_llm(...)` não muda.
**EXEMPLOS:**
- Zeus nega com "espere" → `{"ok": False, "error": "Zeus: espere", "task_id": None, ...}` e nada vai para a fila
- Zeus aprova com "só o cache" → o prompt leva `[ZEUS · ORDEM] só o cache`
**CASOS-LIMITE:** `quem == "ninguem"` → o prompt fica como está hoje
**PASSOS:**
1. Em `pedir_llm`, troque só este trecho:
=== EDITAR gateway/panteao.py ===
<<<<
    from . import zeus_haiku
    prompt_final = zeus_haiku.aviso(agente) + prompt_final      # todo agente sabe como pedir prioridade ao Zeus
====
    from . import zeus_ordem
    ordem = zeus_ordem.perguntar(agente, titulo)
    if not ordem["aprova"]:
        return {"ok": False, "error": f"Zeus: {ordem['porque']}", "response": "", "model": m, "task_id": None, "priority": prio}
    if ordem["quem"] != "ninguem":
        prompt_final = f"[ZEUS · ORDEM] {ordem['porque']}\n\n{prompt_final}"
    from . import zeus_haiku
    prompt_final = zeus_haiku.aviso(agente) + prompt_final      # todo agente sabe como pedir prioridade ao Zeus
>>>>
=== fim ===
**NÃO FAÇA:** não mexa em outra função de `panteao.py`; não mude o resto de `pedir_llm`; não escreva o arquivo de teste.
