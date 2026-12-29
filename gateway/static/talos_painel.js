// 🗿 Aba "Talos" do painel (fonte: gateway/talos.py). Usa as funções do painel: api, act, esc, ago, render.
(function () {
  const ACAO = { frear: "🛑 Freou a fila", soltar_modelos: "🍃 Soltou modelos", nada: "👀 Nada a soltar", ajustar_limite_swap: "🎚️ Mudou o limite" };
  const dt = (t) => new Date(t * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const est = (e) => (e ? `livre ${e.livre_gb} · swap ${e.swap_gb}` : "medindo…");
  const vazio = (n, t) => `<tr><td colspan="${n}" class="muted">${t}</td></tr>`;

  const AZUL = "#2a78d6", LARANJA = "#eb6834", VERDE = "#16a34a", ROXO = "#9333ea", CIANO = "#0891b2", VERMELHO = "#dc2626";   // paleta validada para claro e escuro

  function svg(L, series, mx, limite, rotulo, limite2) {
    const t0 = L[0].ts, t1 = L[L.length - 1].ts;
    const x = (t) => (((t - t0) / (t1 - t0)) * 1000).toFixed(1), y = (v) => (156 - (v / mx) * 150).toFixed(1);
    const linha = ([c, cor]) => `<polyline fill="none" stroke="${cor}" stroke-width="2" vector-effect="non-scaling-stroke" points="${L.filter((l) => l[c] != null).map((l) => x(l.ts) + "," + y(l[c])).join(" ")}"/>`;
    const ref2 = limite2 != null ? `<line x1="0" x2="1000" y1="${y(limite2)}" y2="${y(limite2)}" stroke="${AZUL}" stroke-dasharray="4 5" vector-effect="non-scaling-stroke"/>` : "";
    return `<svg viewBox="0 0 1000 160" preserveAspectRatio="none" style="width:100%;height:160px;display:block" role="img" aria-label="${rotulo}">${series.map(linha).join("")}
<line x1="0" x2="1000" y1="${y(limite)}" y2="${y(limite)}" stroke="var(--muted)" stroke-dasharray="6 5" vector-effect="non-scaling-stroke"/>${ref2}</svg>
<div class="small muted">${dt(t0)} até ${dt(t1)} · escala de 0 a ${mx.toFixed(0)}</div>`;
  }

  function svgTempCards(Q, C, mxT, entrarC, sairC, LL) {
    const W = 1000, H = 190, PL = 42, PR = 44, PT = 14, PB = 16, UW = W - PL - PR, UH = H - PT - PB;
    const t0 = Q[0].ts, t1 = Math.max(t0 + 1, Q[Q.length - 1].ts);
    const x = (t) => (PL + Math.max(0, Math.min(1, (t - t0) / (t1 - t0))) * UW).toFixed(1);
    const yT = (v) => (PT + UH - (Math.max(0, v) / mxT) * UH).toFixed(1);
    const brutoC = Math.max(4, ...C.flatMap((c) => [c.local || 0, c.agy || 0]));
    const mxC = Math.ceil(brutoC / 4) * 4;
    const yC = (v) => (PT + UH - (Math.max(0, v) / mxC) * UH).toFixed(1);
    const grade = [0, 0.5, 1].map((f) => {
      const yy = yT(mxT * f);
      return `<line x1="${PL}" x2="${W - PR}" y1="${yy}" y2="${yy}" stroke="var(--line)" stroke-width="1" stroke-dasharray="${f === 0 ? "" : "4 4"}"/>`
        + `<text x="${PL - 6}" y="${(+yy + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="var(--muted)">${Math.round(mxT * f)}°</text>`
        + `<text x="${W - PR + 6}" y="${(+yy + 4).toFixed(1)}" text-anchor="start" font-size="11" fill="var(--muted)">${Math.round(mxC * f)}</text>`;
    }).join("");
    const tempPts = Q.map((l) => `${x(l.ts)},${yT(l.temp_c)}`).join(" ");
    const cardSerie = (campo, cor, rot) => {
      if (!C.length) return "";
      const pts = C.map((c) => `${x(c.ts)},${yC(c[campo] || 0)}`).join(" ");
      const bolinhas = C.filter((c) => (c[campo] || 0) > 0).map((c) => {
        const tip = `${dt(c.hora ?? c.ts)} · ${rot}: ${c[campo]} card(s) concluído(s)`;
        return `<circle cx="${x(c.ts)}" cy="${yC(c[campo])}" r="3.5" fill="${cor}" stroke="var(--card, #111)" stroke-width="1"><title>${esc(tip)}</title></circle>`;
      }).join("");
      return `<polyline fill="none" stroke="${cor}" stroke-width="2.2" points="${pts}"/>${bolinhas}`;
    };
    const mxL = Math.max(4, ...LL.map((l) => l.llm || 0));
    const llmSerie = (campo, cor, rot) => {
      if (!LL.length) return "";
      const yL = (v) => (PT + UH - (v / mxL) * UH).toFixed(1);
      const pts = LL.map((l) => `${x(l.ts)},${yL(l[campo] || 0)}`).join(" ");
      const bolinhas = LL.filter((l) => l[campo] > 0).map((l) =>
        `<circle cx="${x(l.ts)}" cy="${yL(l[campo])}" r="3" fill="${cor}"><title>${esc(`${dt(l.hora)} · ${l[campo]} ${rot}`)}</title></circle>`).join("");
      return `<polyline fill="none" stroke="${cor}" stroke-width="1.6" points="${pts}"/>${bolinhas}`;
    };
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:190px;display:block" role="img" aria-label="Temperatura do chip e cards concluídos por LLM local e agy">
${grade}
<line x1="${PL}" x2="${W - PR}" y1="${yT(entrarC)}" y2="${yT(entrarC)}" stroke="var(--muted)" stroke-dasharray="6 5"/>
<line x1="${PL}" x2="${W - PR}" y1="${yT(sairC)}" y2="${yT(sairC)}" stroke="${AZUL}" stroke-dasharray="4 5"/>
<polyline fill="none" stroke="${LARANJA}" stroke-width="2" points="${tempPts}"/>
${cardSerie("local", VERDE, "LLM local")}
${cardSerie("agy", ROXO, "agy")}
${llmSerie("llm", CIANO, "chamada(s) de LLM")}
${llmSerie("erros", VERMELHO, "erro(s)")}
</svg>
<div class="small muted">${dt(t0)} até ${dt(t1)} · esquerda: 0 a ${mxT.toFixed(0)} °C · direita: 0 a ${mxC} cards concluídos/h · chamadas e erros: escala própria, 0 a ${mxL}/h</div>`;
  }

  function grafico(d) {
    const L = d.leituras, mc = d.modo_calor || {}, sairC = mc.sair_c ?? 76, entrarC = mc.entrar_c ?? 94;
    if (L.length < 2) return '<p class="muted small">Ainda sem leituras suficientes.</p>';
    const mx = Math.max(8, ...L.map((x) => Math.max(x.swap_gb, x.livre_gb)));
    const Q = L.filter((l) => l.temp_c != null);
    const C = Array.isArray(d.cards_24h) ? d.cards_24h : [];
    const totLocal = C.reduce((s, c) => s + (c.local || 0), 0);
    const totAgy = C.reduce((s, c) => s + (c.agy || 0), 0);
    const LL = Array.isArray(d.llm_24h) ? d.llm_24h : [];
    const totLlm = LL.reduce((s, l) => s + (l.llm || 0), 0);
    const totErros = LL.reduce((s, l) => s + (l.erros || 0), 0);
    return `<div class="small muted"><span style="color:${LARANJA}">■</span> Swap &nbsp; <span style="color:${AZUL}">■</span> Memória livre (GB) &nbsp; tracejado: limite do freio, ${d.limite_swap_gb} GB</div>
${svg(L, [["swap_gb", LARANJA], ["livre_gb", AZUL]], mx, d.limite_swap_gb, "Swap e memória livre")}
<div class="small muted" style="margin-top:12px"><span style="color:${LARANJA}">■</span> Temperatura (°C)${Q.length ? `, agora ${Q[Q.length - 1].temp_c}` : ""} &nbsp; <span style="color:${VERDE}">━</span> Cards LLM local (${totLocal}) &nbsp; <span style="color:${ROXO}">━</span> Cards agy (${totAgy}) &nbsp; <span style="color:${CIANO}">━</span> Chamadas LLM (${totLlm}) &nbsp; <span style="color:${VERMELHO}">━</span> Erros (${totErros}) · tracejados: fecha Ollama (${entrarC} °C) · volta locais (${sairC} °C)</div>
${Q.length < 2 ? '<p class="muted small">Ainda sem leituras de temperatura.</p>' : svgTempCards(Q, C, Math.max(100, ...Q.map((l) => l.temp_c)), entrarC, sairC, LL)}`;
  }

  function blocoCalor(mc) {
    if (!mc) return "";
    const entrar = mc.entrar_c ?? 94, sair = mc.sair_c ?? 76, sw = mc.swap_sair_gb ?? 4.5, lv = mc.livre_sair_gb ?? 2;
    const sairMin = Math.round((mc.sair_s ?? 120) / 60), maxMin = Math.round((mc.max_pausa_s ?? 900) / 60);
    const cor = mc.ativo ? "var(--warn)" : mc.pausado ? "var(--muted)" : "var(--ok)";
    const estadoTxt = mc.pausado ? "Proteção térmica pausada" : mc.ativo
      ? `ATIVO desde ${dt(mc.desde)} — Ollama fechado; esteira usa NVIDIA → agy${mc.frio_desde ? " · esfriando estável desde " + dt(mc.frio_desde) : ""}`
      : "Inativo — modelos locais operando com prioridade (respiro de 15 s acima de 86 °C)";
    return `<div class="card" style="margin-bottom:12px;border-left:4px solid ${cor}">
<h3>🌡️ Modo calor (Local → NVIDIA → agy) <span class="chip" style="color:${cor}">${mc.pausado ? "pausado" : mc.ativo ? "ativo (externo)" : "locais ativos"}</span></h3>
<div>${esc(estadoTxt)}</div>
<div class="muted small" style="margin-top:4px">Respiro de 15 s entre tarefas a partir de <b>86 °C</b> · fecha Ollama só em <b>&ge; ${entrar} °C</b> por 2 min · religa com <b>&le; ${sair} °C</b>, swap <b>&le; ${sw} GB</b>, livre <b>&ge; ${lv} GB</b> e pressão <b>normal</b> por ${sairMin} min (ou após ${maxMin} min se &lt; 85 °C fora de crítico).</div></div>`;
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
