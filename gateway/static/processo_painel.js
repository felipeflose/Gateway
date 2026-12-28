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
