# Mac frio na página do Talos (24/12/2026)

Felipe (24/12/2026): o KPI de calor aparece na página do Talos. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Cartão Mac frio na aba Talos
**Arquivos:** gateway/static/talos_painel.js, tests/test_talos_calor_pagina.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/static/talos_painel.js && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_calor_pagina.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-calor-2-pagina-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_calor_pagina.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_calor_pagina.py'],capture_output=True,text=True).stdout.strip()!='bab0a0c20d7771a22ca83306c017f067038a8892'))"`
**Nível:** pleno
**O QUE:** Um cartão "🌡️ Mac frio" na função `window.VIEW_TALOS`, antes do cartão das últimas 24 horas.
**ASSINATURA:** `window.VIEW_TALOS(v)` não muda.
**EXEMPLOS:**
- `d.metricas` com `{id: "quente_24h_pct", nome: "Tempo acima de 85 °C em 24 h (%)", valor: 30, ok: false}` → um `kpi(...)` vermelho
- nenhuma das três medidas em `d.metricas` → o cartão mostra só o título
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Use EDITAR com este trecho exato como âncora:
```
<div class="card" style="margin-bottom:12px"><h3>Últimas 24 horas</h3>${grafico(d)}</div>
```
2. Ponha antes dele, repetindo a âncora depois:
```
<div class="card" style="margin-bottom:12px"><h3>🌡️ Mac frio</h3><div class="kpis">${d.metricas.filter((x) => ["quente_24h_pct", "temp_media_24h_c", "ia_ritmo_pct"].includes(x.id)).map((x) => kpi(esc(x.nome), x.valor, x.ok)).join("")}</div></div>
```
**NÃO FAÇA:** não mude `grafico`, `svg` nem os outros cartões.
