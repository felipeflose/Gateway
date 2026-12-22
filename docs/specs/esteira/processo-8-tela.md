# Métricas de processo, parte 8: o quadro da tela (22/12/2026)

Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `processo_painel.js`
**Arquivos:** gateway/static/processo_painel.js (novo), tests/test_processo_tela.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_tela.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-8-tela-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_tela.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_tela.py'],capture_output=True,text=True).stdout.strip()!='9b64df6962f5c3e9f10c2e9ed224df4a52f3fc64'))"`
**Nível:** junior
**O QUE:** Arquivo novo que desenha a tabela dos agentes (o pior primeiro) e o detalhe das 100 métricas de um agente. Ligar na aba é a parte 10.
**ASSINATURA:** `processosTabela(e)` → HTML; `processoDetalhe(d)` → HTML; `montarProcessos()` e `abrirProcesso(agente)` → assíncronas, escrevem na página
**EXEMPLOS:**
- notas 90, `null` e 10 → a ordem na tela é 10, 90, sem dado
- métrica com `minimo` 0.3 e `maximo` 3 → meta `mínimo 0.3, até 3`
**CASOS-LIMITE:** nenhum agente, ou rota fora do ar → "Ainda sem medição."; `valor` `null` → "sem dado"
**PASSOS:**
1. Responda com o arquivo inteiro, um só bloco, exatamente assim:

```
=== gateway/static/processo_painel.js ===
// Métricas de processo (fonte: gateway/processo.py). Usa as funções do painel: api e esc.
(function () {
  const COR = { verde: "var(--ok)", vermelho: "var(--bad)", cinza: "var(--muted)" };
  const ORDEM = { vermelho: 0, verde: 1, cinza: 2 };

  window.processosTabela = (e) => {
    const L = Object.entries(e.agentes).sort((a, b) => (a[1].nota ?? 999) - (b[1].nota ?? 999));
    if (!L.length) return '<div class="card"><h3>🎛️ Métricas de processo</h3><div class="muted">Ainda sem medição.</div></div>';
    return `<div class="card"><h3>🎛️ Métricas de processo</h3><div class="tbl"><table><tr><th>Agente</th><th>Na meta</th><th>Verdes</th><th>Fora</th><th>Sem dado</th></tr>${L.map(([a, d]) =>
      `<tr style="cursor:pointer" onclick="abrirProcesso('${esc(a)}')"><td>${esc(a)}</td><td>${d.nota == null ? "sem dado" : d.nota + "%"}</td><td>${d.verde}</td><td>${d.vermelho}</td><td>${d.cinza}</td></tr>`).join("")}</table></div><div id="processo-detalhe"></div></div>`;
  };

  window.processoDetalhe = (d) => {
    const meta = (m) => [m.minimo == null ? "" : "mínimo " + m.minimo, m.maximo == null ? "" : "até " + m.maximo].filter(Boolean).join(", ");
    const M = [...d.metricas].sort((a, b) => ORDEM[a.cor] - ORDEM[b.cor]);
    return `<h4>${esc(d.agente)}</h4><div class="tbl"><table><tr><th>Processo</th><th>Medida</th><th>Agora</th><th>Meta</th></tr>${M.map((m) =>
      `<tr><td>${esc(m.processo)}</td><td>${esc(m.nome)}</td><td style="color:${COR[m.cor]}">${m.valor == null ? "sem dado" : m.valor + " " + esc(m.unidade)}</td><td>${meta(m)}</td></tr>`).join("")}</table></div>`;
  };

  window.montarProcessos = async () => {
    const e = await api("/v1/processos").catch(() => ({ agentes: {} }));
    const alvo = document.getElementById("processos");
    if (alvo) alvo.innerHTML = window.processosTabela(e);
  };

  window.abrirProcesso = async (agente) => {
    document.getElementById("processo-detalhe").innerHTML = window.processoDetalhe(await api("/v1/processos/" + encodeURIComponent(agente)));
  };
})();
=== fim ===
```
**NÃO FAÇA:** não mexa em `panel.html` nem em `omega_painel.js`; não escreva o arquivo de teste.
