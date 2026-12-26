# Tela dos turnos (24/12/2026)

Felipe (24/12/2026): quer ver os turnos numa página no Olimpo. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A página
**Arquivos:** gateway/static/turnos_painel.js (novo), tests/test_turnos_tela.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/static/turnos_painel.js && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos_tela.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-5-tela-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos_tela.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos_tela.py'],capture_output=True,text=True).stdout.strip()!='c5738df619ccca84b0bfe1758a88bdb3ea2b59f3'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que define `window.VIEW_TURNOS(v)` e escreve a página em `v.innerHTML`.
**ASSINATURA:** `window.VIEW_TURNOS = async (v) => { ... }`, dentro de `(function () { ... })();`
**EXEMPLOS:**
- `await api("/v1/turnos")` → `{agora, de_dia, cards_por_janela, virada, leva: {cards: ["KAN-1"], quem, porque}}`
- `await api("/v1/talos")` → `{metricas: [{id, nome, valor, meta, ok}]}`
**CASOS-LIMITE:** `leva` é `{}` → "Nenhuma leva nesta janela."; medida ausente em `metricas` → não aparece
**PASSOS:**
1. `api` e `esc` já existem na página: use `api(caminho)` para ler e `esc(texto)` em todo texto vindo dos dados.
2. Cartão 1, "🕰️ Turno agora": se `de_dia`, "Dia útil: o Investigador na frente, " + `cards_por_janela` + " card por janela"; senão "Roda tudo". Mais "Vira em " + `new Date(virada * 1000).toLocaleString("pt-BR")`.
3. Cartão 2, "📅 Horários": tabela fixa: "Segunda a sexta, 06:30 às 18:30" → "Investigador na frente, 1 card por janela do Jano"; "Noite (18:30 às 06:30)" → "Roda tudo"; "Sábado e domingo, até segunda 06:30" → "Roda tudo".
4. Cartão 3, "⚡ Leva do Zeus": os `leva.cards`, `leva.porque` e `leva.quem`.
5. Cartão 4, "🌡️ Mac": das `metricas`, as de `id` em `["temperatura_c", "quente_24h_pct", "temp_media_24h_c", "ia_ritmo_pct"]`, com nome, valor, meta, em `var(--ok)` se `ok`, senão `var(--bad)`.
6. Cada cartão é `<div class="card" style="margin-bottom:12px">`.
**NÃO FAÇA:** não mexa em `panel.html`; não use biblioteca; não faça `POST`.
