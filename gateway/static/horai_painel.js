// ⏳ Hórai: a janela e as métricas dela. Só leitura.
(function () {
  "use strict";
  const dt = (t) => new Date(t * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const val = (x) => (x == null ? '<span class="muted">sem dado</span>' : esc(x));
  const vazio = (n, t) => `<tr><td colspan="${n}" class="muted">${t}</td></tr>`;
  const periodo = (j) => `${esc(j.nome)} (${dt(j.ini)} até ${dt(j.fim)})`;

  window.VIEW_HORAI = async (v) => {
    const d = await api("/v1/horai"), grupos = {};
    d.metricas.forEach((m) => (grupos[m.grupo] = grupos[m.grupo] || []).push(m));
    v.innerHTML = `<div class="card" style="margin-bottom:12px;border-left:4px solid #7c3aed">
<h3>⏳ Hórai, dona da janela</h3><div class="muted small">Agora: <b>${periodo(d.atual)}</b>. Anterior: ${periodo(d.anterior)}. Por enquanto só observa e avisa no grupo.</div>
<div class="muted small">${d.metricas.length} métricas.</div></div>
<div class="card" style="margin-bottom:12px;border-left:4px solid ${d.subidas.aberta ? "var(--ok)" : "#7c3aed"}"><h3>🚪 Horários de subida para a produção</h3>
<div>${d.subidas.aberta ? "<b>Janela aberta agora</b>" : "Janela fechada"}${d.subidas.ligada ? ". Abre a cada hora cheia e dura 15 minutos." : ". Sem horário marcado."}</div>
<div class="tbl"><table><tr><th>Abre</th><th>Fecha</th></tr>${d.subidas.horarios.map((h, i) => `<tr><td>${dt(h.abre)}${i === 0 && d.subidas.aberta ? " (agora)" : ""}</td><td>${dt(h.fecha)}</td></tr>`).join("")}</table></div>
<div class="muted small">Esperando para subir: ${d.subidas.esperando.length ? d.subidas.esperando.map(esc).join(", ") : "nada"}. Trabalhando agora: ${(d.subidas.ocupado || []).map(esc).join(", ") || "nada"}.</div>
<div class="muted small">Períodos da Hórai: Dia, segunda a sexta, 06:30 às 18:30. Noite, segunda a quinta, 18:30 às 06:00. Fim de semana, sexta 18:30 a segunda 06:00.</div></div>
<div class="card" style="margin-bottom:12px"><h3>📊 Todas as janelas, total de cada uma</h3><div class="muted small">Respostas de IA por dono. Vetores não contam.</div><div class="tbl"><table><tr><th>Janela</th><th>Período</th><th>Apps</th><th>Esteira</th><th>Gateway para si</th><th>Canceladas</th><th>Falhas</th><th>Entregas do Jano</th><th>Temp. média</th><th>Pico</th><th>Min. acima de 85 °C</th></tr>
${d.janelas.map((w, i) => `<tr><td>${esc(w.nome)}${i ? "" : " (em andamento)"}</td><td>${dt(w.ini)} até ${dt(w.fim)}</td><td>${w.apps.concluidas}</td><td>${w.esteira.concluidas}</td><td>${w.gateway.concluidas}</td><td>${w.apps.canceladas + w.esteira.canceladas + w.gateway.canceladas}</td><td>${w.apps.falhas + w.esteira.falhas + w.gateway.falhas}</td><td>${w.jano}</td><td>${val(w.temp_media)}</td><td>${val(w.temp_pico)}</td><td>${w.minutos_quentes}</td></tr>`).join("")}</table></div></div>
<div class="card" style="margin-bottom:12px"><h3>🕐 Entregas por hora, últimas 48 h</h3><div class="tbl"><table><tr><th>Hora</th><th>Temp. média</th><th>Pico</th><th>Respostas de IA</th><th>Da esteira</th><th>Entregas do Jano</th></tr>
${d.por_hora.map((h) => `<tr><td>${dt(h.hora)}</td><td style="color:${h.temp_media > 80 ? "var(--bad)" : "inherit"}">${val(h.temp_media)}</td><td>${val(h.temp_pico)}</td><td>${h.respostas}</td><td>${h.esteira}</td><td>${h.jano}</td></tr>`).join("") || vazio(6, "Sem dado.")}</table></div></div>
<div class="card" style="margin-bottom:12px"><h3>📣 Avisos no grupo</h3><table>${d.avisos.map((a) => `<tr><td>${dt(a.ts)}</td><td style="white-space:pre-line">${esc(a.texto)}</td><td>${a.enviado ? "enviado" : "não enviado"}</td></tr>`).join("") || vazio(3, "Nenhum ainda: o primeiro sai na próxima ronda.")}</table></div>
<div class="grid">${Object.entries(grupos).map(([g, ms]) => `<div class="card"><h3>${esc(g)}</h3><table><tr><th>Métrica</th><th>Janela atual</th><th>Anterior</th></tr>
${ms.map((m) => `<tr><td>${esc(m.nome)}</td><td>${val(m.valor)}</td><td class="muted">${val(m.anterior)}</td></tr>`).join("")}</table></div>`).join("")}</div>`;
  };
})();
