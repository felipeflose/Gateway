# Métrica: espera da esteira na fila de IA (22/12/2026)

Medido em 22/12/2026: de 21/12 08:51 até 22/12 06:30 nenhum card passou. Os pedidos `sdlc` esperaram 80–160 min na
fila (os de P0/P1 esperaram 0–2 min) e o painel da esteira não mostrava isso: só conta cards. Esta métrica mede a
espera em `ai_tasks` e liga um alerta, para a esteira (e o Cérbero) verem a fome antes de virar dia parado.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== caminho ===`.

## Tarefas

### T1 — `espera_fila()` e o bloco `fila_sdlc` no painel da esteira
**Arquivos:** gateway/sdlc_fila_metrica.py (novo), gateway/sdlc_metricas.py, tests/test_sdlc_fila_metrica.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_sdlc_fila_metrica.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/fila-metrica-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_sdlc_fila_metrica.py','tests/test_sdlc_estrutura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_sdlc_fila_metrica.py'],capture_output=True,text=True).stdout.strip()!='8c44aaafc6eb391c737a91d32caf87e184eeeadd'))"`
**Nível:** junior
**O QUE:** Função nova que lê os pedidos `sdlc` das últimas `horas` em `ai_tasks` e devolve contagens, espera típica, espera máxima, o pedido mais velho ainda na fila e um alerta; o `coletar_metricas()` passa a trazer esse resultado na chave `fila_sdlc`.
**ASSINATURA:** `espera_fila(horas=24, agora=None)` → dict com as chaves `pedidos`, `concluidos`, `falharam`, `cancelados`, `na_fila`, `espera_p50_s`, `espera_max_s`, `mais_velho_na_fila_s`, `alerta`
**EXEMPLOS:**
- banco sem pedidos `sdlc` → `{"pedidos": 0, "concluidos": 0, "falharam": 0, "cancelados": 0, "na_fila": 0, "espera_p50_s": None, "espera_max_s": None, "mais_velho_na_fila_s": 0, "alerta": False}`
- esperas de 100, 300 e 1000 s → `espera_p50_s` = `300.0` (o do meio da lista ordenada, índice `len // 2`), `espera_max_s` = `1000.0`
- um pedido `queued` criado há 3700 s → `alerta` = `True`
**CASOS-LIMITE:**
- só entram linhas com `category = 'sdlc'` e `created_at >= agora - horas * 3600`
- espera = `started_at - created_at`, só das linhas com `started_at` que não é `None` (use `is not None`)
- `alerta` = `mais_velho_na_fila_s > 3600` ou `(espera_p50_s or 0) > 1800`
- `agora=None` → `time.time()`; números com `round(x, 1)`
**PASSOS:**
1. Crie `gateway/sdlc_fila_metrica.py` com `import time` e `from . import db`.
2. Em `espera_fila`, busque as linhas com `db.query("SELECT status, created_at, started_at FROM ai_tasks WHERE category = ? AND created_at >= ?", ("sdlc", agora - horas * 3600))`.
3. Com um `for` sobre as linhas, conte por `status` (`completed`, `failed`, `cancelled`, `queued`), junte as esperas numa lista e guarde o maior `agora - created_at` entre as `queued`.
4. Ordene a lista de esperas e monte o dicionário do EXEMPLO.
5. Em `gateway/sdlc_metricas.py`, use só EDITAR (arquivo grande) com estes dois trechos exatos:
   - `    dora = metricas_dora()` vira essa mesma linha seguida de `    from . import sdlc_fila_metrica` e `    fila_sdlc = sdlc_fila_metrica.espera_fila()`
   - `        "dora": dora,` vira essa mesma linha seguida de `        "fila_sdlc": fila_sdlc,`
**NÃO FAÇA:** não use `while`; não mexa em nenhuma outra função de `sdlc_metricas.py` (`metricas_dora`, `metricas_por_epico`, `exportar_prometheus` continuam iguais); não escreva o arquivo de teste; não crie tabela nem chave nova no `kv`.
