# Oferta de IA, parte 3: ligar na entrada da fila (22/12/2026)

**Espera:** só vai para a caixa depois que `prometeu-oferta-1-decidir.md` e `prometeu-oferta-2-avisar.md` forem aplicadas.
Vale para quem pede sem escolher modelo (`auto`). Função ainda sem todas as provas segue como hoje.
A esteira escolhe os modelos dela em `~/sdlc/sdlc/sdlc_laco.py` e fica para uma parte 4, no repo sdlc.
A fila só oferece IA que provou, na Arena, que é boa naquela função. Sem nenhuma: não oferece, comenta no card,
registra no Tártaro e avisa no Olimpo com o motivo (Felipe, 22/12/2026).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — a fila pergunta antes de oferecer
**Arquivos:** gateway/main.py, tests/test_oferta_fila.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_oferta_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-oferta-3-ligar-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_oferta_fila.py','tests/test_oferta_ia.py','tests/test_oferta_aviso.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_oferta_fila.py'],capture_output=True,text=True).stdout.strip()!='2cb1c9975a626a81314e4c47a9df7475efdda6fe'))"`
**Nível:** junior
**O QUE:** Uma troca em `gateway/main.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- pedido `auto` e nenhuma arma aprovada → resposta 409 com `"error": "sem_ia"` e o motivo; nada entra na fila
- pedido `auto` e uma arma aprovada → vai para a fila com ela
**CASOS-LIMITE:** quem mandou o nome do modelo → não muda nada
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
        modelo_req = esc["model"]
        opts = payload.setdefault("options", {})
====
        modelo_req = esc["model"]
        from . import arena_prometeu, atlas, oferta_aviso, oferta_ia, sdlc_agente
        oferta = oferta_ia.decidir(esc["funcao"], arena_prometeu.provas_validas(), atlas._modelos_instalados_fila())
        if oferta["situacao"] == "nao_tem":       # ninguém provou que sabe fazer: não oferece IA, avisa e explica
            card = oferta_aviso.card_do_titulo(body.get("title"))
            threading.Thread(target=oferta_aviso.avisar, args=(esc["funcao"], oferta["motivo"], a["name"]),
                             kwargs={"card": card, "jira": sdlc_agente._jira() if card else None}, daemon=True).start()
            return JSONResponse({"ok": False, "error": "sem_ia", "funcao": esc["funcao"], "motivo": oferta["motivo"]},
                                status_code=409)
        if oferta["situacao"] == "tem" and (not permitidos or "*" in permitidos or oferta["model"] in permitidos):
            modelo_req = oferta["model"]
        opts = payload.setdefault("options", {})
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não use `while`; não escreva o arquivo de teste.
