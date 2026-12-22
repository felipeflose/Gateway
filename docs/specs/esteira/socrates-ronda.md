# Sócrates pergunta sobre todas as métricas: a ronda (22/12/2026)

Felipe, 22/12/2026: "temos mais de 3000 métricas e ele não questiona todas". Medido: o ciclo olha 177 indicadores
resumidos; guardadas uma a uma há 3.900 (2.400 de agentes, 800 de apps, 700 do Tártaro), 710 fora do verde.
A ronda faz 60 perguntas por ciclo, começando pelas piores, até passar por todas, e recomeça. Fica no `kv`: não abre
card nem delegação, porque 710 pedidos de uma vez entupiriam a esteira.
Ligar no ciclo é `docs/specs/esteira-espera/socrates-ronda-ligar.md`, depois que esta for aplicada.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `todas()`, `pergunta()` e `passo()`
**Arquivos:** gateway/socrates_ronda.py (novo), tests/test_socrates_ronda.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_ronda.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-ronda-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_ronda.py']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_ronda.py'],capture_output=True,text=True).stdout.strip()!='3ba3d5c70ebe52df212e3c9a36dd432cb6035c3e'))"`
**Nível:** junior
**O QUE:** Arquivo novo que lê as métricas das três tabelas de maturidade, faz uma pergunta para cada e anda um lote por vez.
**ASSINATURA:** `todas()` → lista de `(dono, metrica)`; `pergunta(dono, m)` → texto; `passo(agora, quantas=60)` → dict
**EXEMPLOS:**
- `pergunta("hercules", {"codigo": "HRC-001", "nome": "x", "valor": "5", "meta": "= 0", "status": "bad"})` → `"hercules, HRC-001 (x) está em 5 e a meta é = 0. Você sabia e deixou, ou nem olhou?"`
- a mesma com `status` `"warn"` → termina em `"Quase bom é bom para quem?"`
- a mesma com `status` `"ok"` → termina em `"Está verde: quem conferiu, além de você?"`
- 4 métricas, `passo(100.0, quantas=3)` duas vezes → 3 perguntas, depois 1; na segunda `cursor` = `0` e `voltas` = `1`
**CASOS-LIMITE:** tabelas vazias → `total` 0, `perguntas` `[]`, `cursor` 0
**PASSOS:** 
1. Crie `gateway/socrates_ronda.py` com docstring, `import json` e `from . import db`.
2. Defina `FINAIS = {"bad": "Você sabia e deixou, ou nem olhou?", "warn": "Quase bom é bom para quem?", "ok": "Está verde: quem conferiu, além de você?"}`, `ORDEM = {"bad": 0, "warn": 1}` e `TABELAS = (("agente_maturidade", "agente"), ("semideus_maturidade", "app"), ("tartaro_maturidade", "escopo"))`.
3. Em `todas`, com um `for tabela, coluna in TABELAS`, leia `db.query(f"SELECT {coluna} AS dono, metricas_json FROM {tabela}")`; o dono da tabela `tartaro_maturidade` é sempre `"tartaro"`. Junte `(dono, m)` para cada `m` de `json.loads(linha["metricas_json"] or "[]")`.
4. Devolva a lista com `sorted(..., key=lambda x: (ORDEM.get(x[1]["status"], 2), x[0], x[1]["codigo"]))`.
5. Em `pergunta`, devolva `f"{dono}, {m['codigo']} ({m['nome']}) está em {m['valor']} e a meta é {m['meta']}. {FINAIS.get(m['status'], FINAIS['ok'])}"`.
6. Em `passo`: `antes = db.kv_get("socrates_ronda") or {}`; `lista = todas()`; `ini = antes.get("cursor", 0)`; se `ini >= len(lista)`, `ini = 0`; `lote = lista[ini:ini + quantas]`; `fim = ini + len(lote)`; `acabou = fim >= len(lista)`.
7. Monte `r` com as chaves `ts` (agora), `total` (`len(lista)`), `fora` (quantas têm `status` diferente de `"ok"`), `cursor` (`0` se `acabou`, senão `fim`), `voltas` (`antes.get("voltas", 0) + (1 if acabou and lista else 0)`) e `perguntas` (lista de `{"dono", "codigo", "status", "pergunta"}` do lote).
8. `db.kv_set("socrates_ronda", r)` e devolva `r`.
**NÃO FAÇA:** não use `while`; não grave em `socrates_interrogatorios` nem chame `atlas`, `olimpo` ou a fila de IA; não crie tabela; não mexa em `gateway/socrates.py`; não escreva o arquivo de teste.
