// 🕰️ Aba "Turnos" do painel. Usa as funções do painel: api, esc.
(function () {
  const METRICAS_MAC = ["temperatura_c", "quente_24h_pct", "temp_media_24h_c", "ia_ritmo_pct"];
  const HORARIOS = [
    ["Segunda a sexta, 06:30 às 18:30", "Investigador na frente, 1 card por janela do Jano"],
    ["Noite (18:30 às 06:30)", "Roda tudo"],
    ["Sábado e domingo, até segunda 06:30", "Roda tudo"],
  ];

  window.VIEW_TURNOS = async (v) => {
    const [t, talos] = await Promise.all([api("/v1/turnos"), api("/v1/talos")]);
    const resumo = t.de_dia
      ? `Dia útil: o Investigador na frente, ${esc(t.cards_por_janela)} card por janela`
      : "Roda tudo";
    const virada = t.virada != null ? new Date(t.virada * 1000).toLocaleString("pt-BR") : "";

    const leva = t.leva || {};
    const cards = Array.isArray(leva.cards) ? leva.cards : [];
    const temLeva = cards.length > 0 || Boolean(leva.porque) || Boolean(leva.quem);
    const blocoLeva = temLeva
      ? `<div><b>Cards:</b> ${cards.map((c) => esc(c)).join(", ") || "—"}</div>` +
        (leva.porque ? `<div style="margin-top:4px"><b>Por quê:</b> ${esc(leva.porque)}</div>` : "") +
        (leva.quem ? `<div class="muted small" style="margin-top:4px"><b>Quem:</b> ${esc(leva.quem)}</div>` : "")
      : '<div class="muted">Nenhuma leva nesta janela.</div>';

    const todas = (talos && Array.isArray(talos.metricas)) ? talos.metricas : [];
    const medidas = METRICAS_MAC.map((id) => todas.find((m) => m && m.id === id)).filter(Boolean);
    const linhasMac = medidas.map((m) => {
      const cor = m.ok ? "var(--ok)" : "var(--bad)";
      return `<tr><td>${esc(m.nome)}</td><td style="color:${cor}">${esc(m.valor)}</td><td class="muted">${esc(m.meta)}</td></tr>`;
    }).join("");

    v.innerHTML =
      `<div class="card" style="margin-bottom:12px"><h3>🕰️ Turno agora</h3>` +
      `<div>${resumo}</div>` +
      (virada ? `<div class="muted small" style="margin-top:4px">Vira em ${esc(virada)}</div>` : "") +
      `</div>` +
      `<div class="card" style="margin-bottom:12px"><h3>📅 Horários</h3><div class="tbl"><table>` +
      HORARIOS.map(([quando, regra]) => `<tr><td>${esc(quando)}</td><td>${esc(regra)}</td></tr>`).join("") +
      `</table></div></div>` +
      `<div class="card" style="margin-bottom:12px"><h3>⚡ Leva do Zeus</h3>${blocoLeva}</div>` +
      `<div class="card" style="margin-bottom:12px"><h3>🌡️ Mac</h3><div class="tbl"><table>` +
      `<tr><th>Medida</th><th>Agora</th><th>Meta</th></tr>${linhasMac}</table></div></div>`;
  };
})();
