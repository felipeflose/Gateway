# Mac frio: o KPI de calor do Talos (24/12/2026)

Felipe (24/12/2026): o Mac mini está muito quente; o Talos cuida deste KPI. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Talos mede o calor
**Arquivos:** gateway/talos_calor.py (novo), tests/test_talos_calor.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/talos_calor.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_calor.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-calor-1-medir-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_calor.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_calor.py'],capture_output=True,text=True).stdout.strip()!='77c89b82b2ad2200b9f29b23283ea84431c4af4b'))"`
**Nível:** pleno
**O QUE:** Arquivo novo com três medidas: tempo quente, temperatura média e ritmo da IA (para o Mac não "esfriar" parando de trabalhar).
**ASSINATURA:** `metricas(agora)` → lista de 3 dicionários com as chaves `id`, `nome`, `valor`, `meta`, `ok`, `porque`
**EXEMPLOS:**
- leituras de 90, 60, 60 e 85 °C nas últimas 24 h → `quente_24h_pct` = `25`, `temp_media_24h_c` = `73.8`
- 70 tarefas concluídas nos 7 dias anteriores e 5 nas últimas 24 h → `ia_ritmo_pct` = `50`
**CASOS-LIMITE:** sem leitura de temperatura → as duas medidas de calor valem `999`; sem tarefa nos 7 dias anteriores → ritmo `100`
**PASSOS:**
1. Docstring e `from . import db`. Não importe `talos`.
2. `db.one(sql, params)` devolve um dicionário; o marcador de parâmetro é `?`.
3. Calor: `SELECT COUNT(temp_c) AS n, AVG(temp_c) AS media, SUM(CASE WHEN temp_c>85 THEN 1 ELSE 0 END) AS q FROM memoria_leituras WHERE ts>?` com `agora-86400`. Se `n` for 0, os dois valores são `999`; senão `round(100*q/n)` e `round(float(media), 1)`.
4. Ritmo: conte `SELECT COUNT(*) AS n FROM ai_tasks WHERE status='completed' AND finished_at>? AND finished_at<=?` duas vezes: `(agora-86400, agora)` e `(agora-8*86400, agora-86400)`. Se a segunda for 0, ritmo `100`; senão `round(100*ultimas/(anteriores/7))`.
5. Nomes, nesta ordem: "Tempo acima de 85 °C em 24 h (%)", "Temperatura média do chip em 24 h (°C)", "Ritmo da IA em 24 h contra a semana (%)".
6. `meta` é o texto `"<= 5"`, `"<= 70"`, `">= 80"`; `ok` é a comparação do valor com o número da meta.
7. `porque`: uma frase curta em português para cada uma.
**NÃO FAÇA:** não grave nada no banco; não chame comandos do sistema; não use `while`.
