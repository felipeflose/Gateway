// 🗿 Aba "Talos" do painel (fonte: gateway/talos.py). Usa as funções do painel: api, act, esc, ago, render.
(function () {
  const ACAO = { frear: "🛑 Freou a fila", soltar_modelos: "🍃 Soltou modelos", nada: "👀 Nada a soltar", ajustar_limite_swap: "🎚️ Mudou o limite" };
  const dt = (t) => new Date(t * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const est = (e) => (e ? `livre ${e.livre_gb} · swap ${e.swap_gb}` : "medindo…");
  const vazio = (n, t) => `<tr><td colspan="${n}" class="muted">${t}</td></tr>`;

  const AZUL = "#2a78d6", LARANJA = "#eb6834";   // par validado para claro, escuro e daltonismo

  function svg(L, series, mx, limite, rotulo, limite2) {
    const t0 = L[0].ts, t1 = L[L.length - 1].ts;
    const x = (t) => (((t - t0) / (t1 - t0)) * 1000).toFixed(1), y = (v) => (156 - (v / mx) * 150).toFixed(1);
    const linha = ([c, cor]) => `<polyline fill="none" stroke="${cor}" stroke-width="2" vector-effect="non-scaling-stroke" points="${L.filter((l) => l[c] != null).map((l) => x(l.ts) + "," + y(l[c])).join(" ")}"/>`;
    const ref2 = limite2 != null ? `<line x1="0" x2="1000" y1="${y(limite2)}" y2="${y(limite2)}" stroke="${AZUL}" stroke-dasharray="4 5" vector-effect="non-scaling-stroke"/>` : "";
    return `<svg viewBox="0 0 1000 160" preserveAspectRatio="none" style="width:100%;height:160px;display:block" role="img" aria-label="${rotulo}">${series.map(linha).join("")}
<line x1="0" x2="1000" y1="${y(limite)}" y2="${y(limite)}" stroke="var(--muted)" stroke-dasharray="6 5" vector-effect="non-scaling-stroke"/>${ref2}</svg>
<div class="small muted">${dt(t0)} até ${dt(t1)} · escala de 0 a ${mx.toFixed(0)}</div>`;
  }

  function grafico(d) {
    const L = d.leituras, mc = d.modo_calor || {}, sairC = mc.sair_c ?? 45;
    if (L.length < 2) return '<p class="muted small">Ainda sem leituras suficientes.</p>';
    const mx = Math.max(8, ...L.map((x) => Math.max(x.swap_gb, x.livre_gb)));
    const Q = L.filter((l) => l.temp_c != null);
    return `<div class="small muted"><span style="color:${LARANJA}">■</span> Swap &nbsp; <span style="color:${AZUL}">■</span> Memória livre (GB) &nbsp; tracejado: limite do freio, ${d.limite_swap_gb} GB</div>
${svg(L, [["swap_gb", LARANJA], ["livre_gb", AZUL]], mx, d.limite_swap_gb, "Swap e memória livre")}
<div class="small muted" style="margin-top:12px">Temperatura do chip (°C)${Q.length ? `, agora ${Q[Q.length - 1].temp_c}` : ""} · tracejado cinza: fecha Ollama (${mc.entrar_c ?? 85} °C) · tracejado azul: volta locais (${sairC} °C)</div>
${Q.length < 2 ? '<p class="muted small">Ainda sem leituras de temperatura.</p>' : svg(Q, [["temp_c", LARANJA]], Math.max(100, ...Q.map((l) => l.temp_c)), mc.entrar_c ?? 85, "Temperatura do chip", sairC)}`;
  }

  function blocoCalor(mc) {
    if (!mc) return "";
    const entrar = mc.entrar_c ?? 85, sair = mc.sair_c ?? 68, sw = mc.swap_sair_gb ?? 4, lv = mc.livre_sair_gb ?? 2;
    const sairMin = Math.round((mc.sair_s ?? 180) / 60), maxMin = Math.round((mc.max_pausa_s ?? 1800) / 60);
    const cor = mc.ativo ? "var(--warn)" : mc.pausado ? "var(--muted)" : "var(--ok)";
    const estadoTxt = mc.pausado ? "Proteção térmica pausada" : mc.ativo
      ? `ATIVO desde ${dt(mc.desde)} — Ollama fechado; esteira usa agy (só gateway/sdlc/mac-mini)${mc.frio_desde ? " · esfriando estável desde " + dt(mc.frio_desde) : ""}`
      : "Inativo — modelos locais operando normalmente no Ollama";
    return `<div class="card" style="margin-bottom:12px;border-left:4px solid ${cor}">
<h3>🌡️ Modo calor (Ollama → agy) <span class="chip" style="color:${cor}">${mc.pausado ? "pausado" : mc.ativo ? "ativo (agy)" : "locais ativos"}</span></h3>
<div>${esc(estadoTxt)}</div>
<div class="muted small" style="margin-top:4px">Fecha Ollama em <b>&ge; ${entrar} °C</b> por 2 min · religa com <b>&le; ${sair} °C</b>, swap <b>&le; ${sw} GB</b>, livre <b>&ge; ${lv} GB</b> e pressão <b>normal</b> por ${sairMin} min (ou após ${maxMin} min se &lt; 80 °C fora de crítico).</div></div>`;
  }

  window.VIEW_TALOS = async (v) => {
    const [d, mat] = await Promise.all([api("/v1/talos"), api("/v1/admin/semideuses/mac-mini/maturidade").catch(() => null)]);
    const fora = d.metricas.filter((m) => !m.ok), a = d.analise, m = d.memoria, mc = d.modo_calor || {};
    const kpi = (r, val, ok) => `<div class="card kpi"><div class="muted small">${r}</div><div class="v" style="color:${ok ? "var(--ok)" : "var(--bad)"}">${esc(val)}</div></div>`;
    const t = (d.metricas.find((x) => x.id === "temperatura_c") || {}), temT = t.valor != null && t.valor !== 999;
    v.innerHTML = `<div class="card" style="margin-bottom:12px;border-left:4px solid #b45309">
<h3>🗿 Talos, semideus do Mac mini <button class="small" onclick="window._semiApp='mac-mini';go('semideuses')">💬 Conversar e ver a ficha</button></h3>
<div class="muted small">Mede a memória a cada 10 segundos, freia a fila antes do travamento, não deixa o Mac dormir e explica cada decisão.</div></div>
<div class="kpis">${kpi("Temperatura do chip", temT ? t.valor + " °C" : "sem leitura", temT && t.ok)}${kpi("Pressão", m.nome, m.nivel === 1)}${kpi("Memória livre", m.livre_gb + " GB", m.livre_gb >= 1.5)}${kpi("Swap", m.swap_gb + " GB", m.swap_gb <= 4.5)}
${kpi("Modo calor", mc.pausado ? "pausado" : mc.ativo ? "ativo (agy)" : "locais", !mc.ativo)}${kpi("Medidas ao vivo", d.metricas.length - fora.length + " de " + d.metricas.length + " na meta", !fora.length)}${mat ? kpi("Maturidade", `Nível ${mat.nivel_int} de 5 (${mat.metricas_ok}/100)`, mat.nivel_int >= 4) : ""}</div>
${blocoCalor(mc)}
<div class="card" style="margin-bottom:12px"><h3>🌡️ Mac frio</h3><div class="kpis">${d.metricas.filter((x) => ["quente_24h_pct", "temp_media_24h_c", "ia_ritmo_pct"].includes(x.id)).map((x) => kpi(esc(x.nome), x.valor, x.ok)).join("")}</div></div>
<div class="card" style="margin-bottom:12px"><h3>Últimas 24 horas</h3>${grafico(d)}</div>
<div class="card" style="margin-bottom:12px"><h3>🌡️ Temperatura por modelo, 24 h</h3><div class="tbl"><table><tr><th>Modelo</th><th>Minutos</th><th>Média</th><th>Pico</th><th>Tempo acima de 85 °C</th></tr>
${(d.por_modelo || []).map((x) => `<tr><td>${esc(x.modelo)}</td><td>${x.minutos}</td><td>${x.media_c} °C</td><td>${x.pico_c} °C</td><td>${x.quente_pct}%</td></tr>`).join("") || vazio(5, "Ainda sem leituras de temperatura.")}</table></div></div>
<div class="card" style="margin-bottom:12px"><h3>🔎 O que o Claude achou</h3>${a ? `<div class="muted small">${dt(a.quando)} · risco ${esc(a.risco)} · chamado porque: ${esc(a.motivo)}</div>
<p>${esc(a.diagnostico)}</p><p><b>Causa:</b> ${esc(a.causa)}</p>${(a.acoes || []).map((x) => `<p><b>${esc(ACAO[x.acao] || x.acao)}:</b> ${esc(x.resultado)}</p>`).join("")}${a.recomendacao ? `<p><b>Para você:</b> ${esc(a.recomendacao)}</p>` : ""}` : '<p class="muted">Ainda não houve análise.</p>'}</div>
<h3>📏 Medidas e metas</h3><div class="tbl" style="margin-bottom:12px"><table><tr><th>Medida</th><th>Agora</th><th>Meta</th><th>Situação</th><th>Por que importa</th></tr>
${[...fora, ...d.metricas.filter((x) => x.ok)].map((x) => `<tr><td>${esc(x.nome)}</td><td>${esc(x.valor)}</td><td>${esc(x.meta)}</td><td style="color:${x.ok ? "var(--ok)" : "var(--bad)"}">${x.ok ? "Na meta" : "Fora"}</td><td class="muted">${esc(x.porque)}</td></tr>`).join("")}</table></div>
<h3>🛑 O que Talos decidiu, e por quê</h3><div class="tbl" style="margin-bottom:12px"><table><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>Por quê</th><th>Resultado</th><th>Antes (GB)</th><th>Depois (GB)</th><th>Ajudou?</th></tr>
${d.decisoes.map((x) => `<tr><td>${dt(x.ts)}</td><td>${x.quem === "claude" ? "Claude" : "Regra"}</td><td>${esc(ACAO[x.acao] || x.acao)}</td><td>${esc(x.porque)}</td><td>${esc(x.resultado)}</td><td>${est(x.antes)}</td><td>${est(x.depois)}</td><td>${x.ajudou == null || x.acao === "nada" ? "" : x.ajudou ? "Sim" : "Não"}</td></tr>`).join("") || vazio(8, "Talos ainda não precisou agir.")}</table></div>
<div class="grid"><div class="card"><h3>🧩 Quem ocupa a memória</h3><table>${Object.entries(d.programas_gb).map(([k, g]) => `<tr><td>${esc(k)}</td><td>${g} GB</td></tr>`).join("") || vazio(2, "Sem leitura.")}</table></div>
<div class="card"><h3>⏸️ Paradas em 7 dias</h3><table>${d.paradas.map((p) => `<tr><td>${dt(p.de)} até ${dt(p.ate)}</td><td>${p.min} min</td></tr>`).join("") || vazio(2, "Nenhuma parada registrada.")}</table></div></div>`;
  };
})();
