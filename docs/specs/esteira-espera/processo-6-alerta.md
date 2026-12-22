# Métricas de processo, parte 6: um alerta por agente (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-4-leitura.md` for aplicada.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `avaliar`, `ronda` e `start_worker`
**Arquivos:** gateway/processo_alerta.py (novo), tests/test_processo_alerta.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_alerta.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-6-alerta-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_alerta.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_alerta.py'],capture_output=True,text=True).stdout.strip()!='e5eef1e3df2fd1af57b491f29124899256806895'))"`
**Nível:** senior
**O QUE:** Arquivo novo que mede de hora em hora e abre no Tártaro um alerta por agente fora do controle, que se fecha sozinho.
**ASSINATURA:** `avaliar(foto)` → dict `{agente: erro_id}`; `ronda(agora)` → `True` se mediu, `False` se não; `start_worker()` → nada
**EXEMPLOS:**
- nota 40 → abre; na ronda seguinte nota 30 → não abre outro
- alerta aberto e nota 60 → continua; nota 70 → fecha
**CASOS-LIMITE:** nota `None` → não abre nem fecha; 4 agentes abaixo de 50 → abre só os 3 piores nesta ronda
**PASSOS:**
1. Crie `gateway/processo_alerta.py` com docstring; importe `logging`, `threading`, `time` e `from . import db, panteao, processo, tartaro`. Defina `log = logging.getLogger("gateway.processo")`, `KV = "processo_alertas"`, `ABRE, FECHA, MAX_NOVOS = 50.0, 70.0, 3` e `VALE_S = 3600`.
2. `avaliar`: `abertos = dict(db.kv_get(KV) or {})`; `novos = 0`; `com_nota = [(d["nota"], a, d) for a, d in foto["agentes"].items() if d["nota"] is not None]`; percorra `sorted(com_nota, key=lambda x: x[:2])` como `nota, agente, d`.
3. Se `agente in abertos and nota >= FECHA`: `tartaro.resolver_erro(abertos.pop(agente), f"Processo de {agente} voltou ao controle: {nota}%")`.
4. Senão, se `agente not in abertos and nota < ABRE and novos < MAX_NOVOS`: `vermelhas` = as 5 primeiras de `d["metricas"]` com `cor` `"vermelho"`; `piores` = `"; ".join` de `f"{m['processo']}: {m['nome']} = {m['valor']} {m['unidade']}"`.
5. Ainda nesse caso: `r = tartaro.registrar_erro(origem="processo", agente=agente, acao_origem=f"processo:{agente}", motivo=f"Processo de {agente} fora do controle: {nota}% na meta. {piores}", erro_bruto=f"processo de {agente} fora do controle", categoria_erro="desconhecido", severidade="media", capturar_infra=False)`; `abertos[agente] = r["erro_id"]`; `novos += 1`.
6. No fim: `db.kv_set(KV, abertos)` e `return abertos`.
7. `ronda(agora)`: se `not panteao.ativo()` ou `agora - (processo.estado()["calculado_em"] or 0) < VALE_S`, `return False`; senão `avaliar(processo.rodar(agora))` e `return True`. (O Gateway reinicia muitas vezes por dia: a hora conta pela foto, não pelo relógio do processo.)
8. `_loop()`: só aqui há `while True:`, e a primeira linha dentro dele é `time.sleep(300)`; depois, num `try`, `ronda(time.time())`; no `except Exception`, `log.exception("ronda das métricas de processo falhou")`.
9. `start_worker()`: `threading.Thread(target=_loop, name="gateway-processo", daemon=True).start()`.
**NÃO FAÇA:** não chame `atlas.criar_delegacao` (já há mais de 500 delegações pendentes); não abra um alerta por métrica; não ligue o worker ao importar; não escreva o arquivo de teste.
