# Ligar a ronda completa no ciclo do Sócrates (22/12/2026)

**Espera:** só vai para a caixa depois que `socrates-ronda.md` e `socrates-ironia-ligar.md` forem aplicadas
(as duas mexem no mesmo caminho; `gateway/socrates_ronda.py` tem de existir no main).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — cada ciclo dá um passo da ronda
**Arquivos:** gateway/socrates.py, tests/test_socrates_ronda_ligar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_ronda_ligar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-ronda-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_ronda_ligar.py','tests/test_socrates_ronda.py','tests/test_socrates_nota.py','tests/test_olimpo_arsenal.py']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_ronda_ligar.py'],capture_output=True,text=True).stdout.strip()!='86385277343c2ed402cd7974961a2d5c717100ed'))"`
**Nível:** junior
**O QUE:** Duas trocas em `gateway/socrates.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- um ciclo → `socrates_ronda.passo` chamado uma vez
- `estado_completo()["ronda"]` → o que está no `kv` em `socrates_ronda`
**CASOS-LIMITE:** nenhum
**PASSOS:** responda com estes dois blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/socrates.py ===
<<<<
        db.kv_set("socrates_nota", {"bons": foto["bons"], "total": foto["total_kpis"], "ts": fim})
====
        db.kv_set("socrates_nota", {"bons": foto["bons"], "total": foto["total_kpis"], "ts": fim})
        from . import socrates_ronda
        socrates_ronda.passo(fim)
>>>>
=== fim ===
=== EDITAR gateway/socrates.py ===
<<<<
            "heartbeat": db.kv_get("socrates_heartbeat"),
====
            "heartbeat": db.kv_get("socrates_heartbeat"),
            "ronda": db.kv_get("socrates_ronda"),
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não use `while`; não escreva o arquivo de teste.
