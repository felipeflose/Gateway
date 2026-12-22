# Métricas de processo, parte 4: leitura do banco e foto (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-2-trabalho.md` e `processo-3-evento.md` forem aplicadas.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `catalogo`, `linhas`, `medir`, `rodar` e `estado`
**Arquivos:** gateway/processo.py (novo), tests/test_processo.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-4-leitura-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo.py','tests/test_processo_comuns.py','tests/test_processo_trabalho.py','tests/test_processo_evento.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo.py'],capture_output=True,text=True).stdout.strip()!='26a104f2a30e613dc88e8ac6330d8d8c218154dc'))"`
**Nível:** senior
**O QUE:** Arquivo novo que lê `config/processos.json`, busca as linhas de cada processo no banco e monta 100 métricas por agente.
**ASSINATURA:** `catalogo()` → dict; `linhas(fonte, filtro, agora)` → lista; `medir(agora)` → dict; `rodar(agora=None)` → dict; `estado()` → dict
O catálogo já existe no repositório: `{"fontes": {nome: {"tabela", "tipo", "inicio", "fim", "status", "alvo", "ok", "ruim", "aberto", "menos_e_bom"}}, "agentes": {agente: [{"nome", "fonte", "filtro": {coluna: [valores]}}]}}`. `fim` e `alvo` podem ser `null`.
**EXEMPLOS:**
- `medir(agora)["agentes"]["cerbero"]["metricas"][0]["id"]` → `"cerbero.01.ritmo"`
- `estado()` sem foto → `{"calculado_em": None, "agentes": {}}`
**CASOS-LIMITE:** consulta que dá erro → aquele processo fica sem linhas, a chave dele entra em `falhas` e o resto continua; nada medido → `nota` `None`
**PASSOS:**
1. Crie `gateway/processo.py` com docstring; importe `json`, `logging`, `time`, `Path`, `from . import db`, `from .processo_comuns import comuns`, `from .processo_evento import evento`, `from .processo_trabalho import trabalho`. Defina `log = logging.getLogger("gateway.processo")`, `ARQUIVO = Path(__file__).resolve().parent.parent / "config" / "processos.json"`, `KV = "processo_foto"`, `JANELA_S = 15 * 86400`.
2. `catalogo()`: devolva `json.loads(ARQUIVO.read_text(encoding="utf-8"))`.
3. `linhas`: `filtro = dict(filtro)`; se `fonte["status"] == "action"`, `filtro["action"] = fonte["ok"] + fonte["ruim"]`. `onde, valores = [], []`. Para cada `coluna, lista` de `filtro.items()`: junte em `onde` o texto `f"{coluna} IN ({','.join('?' * len(lista))})"` e some `lista` a `valores`.
4. Ainda em `linhas`: `tempo = f"{fonte['inicio']} >= ?"` e junte `agora - JANELA_S` a `valores`. Se `fonte["aberto"]` não é vazio, `tempo = f"({tempo} OR {fonte['status']} IN ({','.join('?' * len(fonte['aberto']))}))"` e some `fonte["aberto"]` a `valores`. Junte `tempo` a `onde`.
5. O SQL é `f"SELECT {fonte['inicio']} AS inicio, {fonte['fim'] or 'NULL'} AS fim, {fonte['status']} AS st, {fonte['alvo'] or 'NULL'} AS alvo FROM {fonte['tabela']} WHERE {' AND '.join(onde)}"`. Para cada `r` de `db.query(sql, valores)`: `st = str(r["st"]).lower()`; `situacao = next((s for s in ("ok", "ruim", "aberto") if st in fonte[s]), "outro")`; junte `{"inicio": float(r["inicio"]), "fim": r["fim"] and float(r["fim"]), "situacao": situacao, "alvo": r["alvo"]}`.
6. `medir`: `cat = catalogo()`; `feitos = {}`; `agentes = {}`; `falhas = []`. Para cada `agente, processos` de `cat["agentes"].items()`: `metricas = []` e, para cada `n, p` de `enumerate(processos, 1)`, `chave = json.dumps([p["fonte"], p["filtro"]], sort_keys=True)`.
7. Se `chave` não está em `feitos`: `fonte = cat["fontes"][p["fonte"]]`; num `try`, `dados = linhas(fonte, p["filtro"], agora)`; no `except Exception`, `log.warning("processo sem leitura: %s", chave, exc_info=True)`, `dados = []` e `falhas.append(chave)`. Depois `resto = trabalho(dados, agora)` se `fonte["tipo"] == "trabalho"`, senão `evento(dados, agora)`; `feitos[chave] = comuns(dados, agora, fonte["menos_e_bom"]) + resto`.
8. Para cada `i` de `feitos[chave]`, junte a `metricas`: `{**i, "id": f"{agente}.{n:02d}.{i['id']}", "processo": p["nome"]}`.
9. No fim de cada agente: `cores = [m["cor"] for m in metricas]`; `verde` e `vermelho` são as contagens; `nota = round(100.0 * verde / (verde + vermelho), 1)` se `verde + vermelho`, senão `None`; `agentes[agente] = {"nota": nota, "verde": verde, "vermelho": vermelho, "cinza": cores.count("cinza"), "metricas": metricas}`.
10. `medir` devolve `{"calculado_em": agora, "falhas": falhas, "agentes": agentes}`.
11. `rodar`: `foto = medir(agora or time.time())`; `db.kv_set(KV, foto)`; `return foto`. `estado`: `return db.kv_get(KV) or {"calculado_em": None, "agentes": {}}`.
**NÃO FAÇA:** não use `while`; não crie tabela; não grave em `agente_maturidade` nem em `semideus_maturidade`; não chame a fila de IA; não mexa em `config/processos.json`; não escreva o arquivo de teste.
