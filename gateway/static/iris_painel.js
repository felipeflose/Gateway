// Aba 🌈 Íris: Mensageira Externa (Muse) · Regra `iris/prioridade-total` · 4 SLOs · Fila Expressa · 100 Métricas (IRI-001..IRI-100)
(function () {
  function fmtHora(ts) {
    if (!ts) return "-";
    try {
      return new Date(ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    } catch (e) {
      return "-";
    }
  }
  const corPct = (v, bom, warn) => (v == null ? "var(--muted)" : v >= bom ? "var(--ok)" : v >= warn ? "var(--warn)" : "var(--bad)");
  const badgeStatus = (s) => {
    const low = String(s || "pendente").toLowerCase();
    const map = {
      aprovado: "var(--ok)", pronto_esteira: "var(--ok)", concluido: "var(--ok)", ok: "var(--ok)",
      assumido: "var(--accent)", pendente: "var(--warn)", warn: "var(--warn)", delegado: "var(--warn)",
      rebaixado: "var(--bad)", rebaixado_zeus: "var(--bad)", erro: "var(--bad)", bad: "var(--bad)"
    };
    const c = map[low] || "var(--muted)";
    return `<span class="chip" style="color:${c};border-color:${c}">${esc(s || "-")}</span>`;
  };
  const renderSlos = (slos) => {
    if (!slos || !slos.length) return "";
    return `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-bottom:12px">${slos.map((s) => {
      const cor = s.ok ? "var(--ok)" : s.severidade === "critica" ? "var(--bad)" : "var(--warn)";
      return `<div class="card" style="border-left:4px solid ${cor};padding:10px">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <b class="small">${s.ok ? "✅" : s.severidade === "critica" ? "🚨" : "⚠️"} ${esc(s.nome)}</b>
          <span class="chip" style="color:${cor}">${esc(s.meta)}</span>
        </div>
        <div style="font-size:20px;font-weight:700;color:${cor};margin:4px 0">${esc(s.valor)}${esc(s.unidade || "")}</div>
        <div class="muted small">${esc(s.detalhe || "")}</div>
      </div>`;
    }).join("")}</div>`;
  };

  window._irisFiltro = window._irisFiltro || { dim: "", st: "", q: "" };

  const linkKey = (k) => `<a href="https://feelipflose.atlassian.net/browse/${esc(k)}" target="_blank" rel="noopener">${esc(k)}</a>`;
  window.VIEW_IRIS = async function (v) {
    const [d, matApi] = await Promise.all([
      api("/v1/admin/iris"),
      api("/v1/admin/iris/maturidade").catch(() => null),
    ]);
    const est = d.estado || {};
    const sa = d.saude || {};
    const mc = d.metricas || {};
    const av = d.ao_vivo || {};
    const mat = matApi || d.maturidade || {};
    const diag = d.diagnostico_ia || {};
    const passos = d.passos || [];
    const cards = d.cards || [];
    const epicos = d.epicos || [];
    const trabalhando = est.etapa && est.etapa !== "vigiando" && est.etapa !== "ocioso" && !est.pausado;
    const corLive = av.status === "gerando_llm" ? "var(--ok)" : av.status === "na_fila" ? "var(--warn)" : trabalhando ? "var(--accent)" : "var(--line)";

    const f = window._irisFiltro;
    const qLow = (f.q || "").trim().toLowerCase();
    const todasMetricas = mat.metricas || [];
    const metricasFilt = todasMetricas.filter((m) => {
      if (f.dim && m.dimensao !== f.dim) return false;
      if (f.st && m.status !== f.st) return false;
      if (qLow && !(`${m.codigo} ${m.nome} ${m.dimensao} ${m.como_subir} ${m.valor}`).toLowerCase().includes(qLow)) return false;
      return true;
    });

    const corMat = corPct(mat.nota_pct, 80, 50);

    v.innerHTML = `
      <div class="card" style="margin-bottom:12px">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <div>
            <h3 style="margin:0">🌈 Íris — Mensageira Externa (Muse) &amp; Prioridade Total
              <span class="chip">${est.pausado ? "⏸️ pausada" : est.worker_ativo ? "🟢 vigilância ativa" : "parada"}</span>
              <span class="chip" style="color:${corPct(d.nota_slos_pct, 80, 50)}">SLOs ${d.nota_slos_pct ?? 100}%</span>
              ${mat.nota_pct != null ? `<span class="chip" style="color:${corMat}">🏆 Nível ${mat.nivel_int ?? 0}/5 (${mat.nota_pct}% · ${mat.metricas_ok ?? 0}/100)</span>` : ""}
            </h3>
            <div class="muted small" style="margin-top:4px">
              <b>Muse no WhatsApp do Felipe:</b> não vive no Mac Mini e não commita código de produção. Lê estado real, abre cards com
              <code>iris/prioridade-total</code> + <code>sdlc/&lt;app&gt;/pronto-para-ia</code> e recebe confirmação automática do ⚡ Zeus.
              O 🧭 Odisseu assume no topo da fila em até 1 ciclo com plano de 1 linha.
            </div>
          </div>
          <div class="row" style="margin-top:0">
            <button class="primary" onclick="act('Sincronizar Íris & Odisseu agora',()=>post('/v1/admin/iris/rodar',{acionar_odisseu:true}))">🔄 Sincronizar Jira &amp; Odisseu</button>
            <button onclick="act('Recalcular 100 métricas da Íris',()=>post('/v1/admin/iris/maturidade/recalcular'))">📊 Recalcular 100 métricas</button>
            <button onclick="act('Diagnosticar fila Íris via IA',()=>post('/v1/admin/iris/diagnosticar'))">🧠 Diagnóstico IA</button>
            ${est.pausado
              ? `<button onclick="act('Retomar Íris',()=>post('/v1/admin/iris/retomar'))">▶️ Retomar</button>`
              : `<button onclick="act('Pausar Íris',()=>post('/v1/admin/iris/pausar',{motivo:'Pausada manualmente'}))">⏸️ Pausar</button>`}
          </div>
        </div>
      </div>

      <div class="card" style="margin-bottom:12px;border-color:${corLive}">
        <h3><span><span class="dot ${trabalhando ? "ok pulse" : est.pausado ? "bad" : ""}"></span>AO VIVO — O que a Íris está acompanhando agora</span>
          <span class="chip" style="color:${corLive}">${esc(av.status || est.etapa || "vigiando")}</span></h3>
        <div style="margin-top:6px">
          <b>Épico guarda-chuva:</b> ${epicos.length ? epicos.map((e) => `${linkKey(e.card_key)} <span class="muted small">(${esc(e.titulo || "")})</span>`).join(" · ") : linkKey("KAN-2397")}
          &nbsp;·&nbsp; <b>Ordem Expressa Atual:</b> ${(sa.fila_ordem || []).length ? (sa.fila_ordem || []).map((k) => linkKey(k)).join(" → ") : '<span class="muted">nenhum card ativo na fila</span>'}
        </div>
        <div style="margin-top:6px">${esc(est.detalhe_atual || av.mensagem || "Monitorando `iris/prioridade-total` no Jira")}</div>
        ${av.tail ? `<pre style="margin:8px 0 0;padding:8px;background:var(--bg);border:1px solid var(--line);border-radius:8px;font-size:12px;max-height:150px;overflow:auto">${esc(av.tail)}</pre>` : ""}
        ${passos.length ? `<div style="margin-top:8px;border-top:1px solid var(--line);padding-top:6px;max-height:130px;overflow:auto;font-family:ui-monospace,Menlo,monospace;font-size:12px">${passos.slice(0, 8).map((p) => `<div><span class="muted">${fmtHora(p.ts)}</span> <span class="chip">${esc(p.etapa)}</span> ${p.alvo ? `<b>${esc(p.alvo)}</b> · ` : ""}${esc(p.detalhe)}</div>`).join("")}</div>` : ""}
      </div>

      ${renderSlos(d.slos)}

      <div class="kpis" style="margin-bottom:12px">
        <div class="card kpi"><div class="muted small">Cards Íris Ativos</div><div class="v">${mc.cards_ativos ?? 0}</div><div class="small muted">${mc.cards_total ?? 0} total · ${mc.cards_concluidos ?? 0} concluídos</div></div>
        <div class="card kpi"><div class="muted small">Zeus Confirmou</div><div class="v" style="color:${corPct(mc.zeus_aprovacao_pct, 80, 50)}">${mc.confirmados_zeus ?? 0}</div><div class="small muted">${mc.rebaixados_zeus ?? 0} rebaixado(s) (${mc.zeus_aprovacao_pct ?? 100}%)</div></div>
        <div class="card kpi"><div class="muted small">Assumidos Odisseu</div><div class="v" style="color:var(--ok)">${mc.assumidos_odisseu ?? 0}</div><div class="small muted">${mc.sem_comentario_sla ?? 0} sem resposta >1 ciclo</div></div>
        <div class="card kpi"><div class="muted small">SLA 1 Ciclo</div><div class="v" style="color:${corPct(mc.cobertura_sla_pct, 99, 75)}">${mc.cobertura_sla_pct ?? 100}%</div><div class="small muted">Roteamento App: ${mc.roteamento_app_pct ?? 100}%</div></div>
        <div class="card kpi"><div class="muted small">100 Métricas Íris</div><div class="v" style="color:${corMat}">${mat.nota_pct ?? "-"}%</div><div class="small muted">${mat.metricas_ok ?? 0}/100 OK · Nível ${mat.nivel_int ?? 0}/5</div></div>
      </div>

      <div class="card" style="margin-bottom:12px">
        <h3>🚀 Fila Prioritária da 🌈 Íris no Topo do Odisseu (${cards.length})
          <span class="muted small">Regra 1–5: topo garantido · plano em 1 linha · Zeus confirma · entrega comentada</span></h3>
        <div class="tbl" style="max-height:42vh"><table>
          <tr><th>#</th><th>Card / Épico</th><th>App</th><th>Labels</th><th>⚡ Zeus</th><th>🧭 Odisseu &amp; Plano (1 linha)</th><th>Marcos Jira</th><th></th></tr>
          ${cards.map((c) => {
            const marcos = [
              c.comentario_assumido ? `<span style="color:var(--ok)">Assumido ✓</span>` : `<span class="muted">Assumido —</span>`,
              c.comentario_rebaixado ? `<span style="color:var(--bad)">Rebaixado ✓</span>` : "",
              c.comentario_concluido ? `<span style="color:var(--ok)">Concluído ✓</span>` : `<span class="muted">Entrega —</span>`,
            ].filter(Boolean).join(" · ");
            return `<tr>
              <td><b>#${c.ordem_fila || "-"}</b></td>
              <td>${linkKey(c.card_key)}<div class="small"><b>${esc((c.titulo || "").slice(0, 75))}</b></div><div class="muted small">Status: ${esc(c.status_jira || "-")} · Ep: ${esc(c.epico || "-")}</div></td>
              <td>${c.app ? `<span class="chip">${esc(c.app)}</span>` : `<span class="muted">-</span>`}</td>
              <td class="small">${(c.labels_lista || []).map((lb) => `<span class="chip">${esc(lb)}</span>`).join(" ") || "-"}</td>
              <td class="small">${badgeStatus(c.zeus_decisao)}${c.zeus_motivo ? `<div class="muted small" style="margin-top:3px">${esc(String(c.zeus_motivo).slice(0, 90))}</div>` : ""}</td>
              <td class="small">${badgeStatus(c.odisseu_status)}${c.nota_odisseu ? ` <b>${c.nota_odisseu}/100</b>` : ""}<div style="margin-top:3px">${esc(c.plano_uma_linha || "Aguardando plano em 1 linha")}</div></td>
              <td class="small">${marcos}<div class="muted small">${ago(c.atualizado_em)}</div></td>
              <td><button class="small" onclick="act('Reavaliar ${esc(c.card_key)}',()=>post('/v1/admin/iris/cards/${esc(c.card_key)}/reavaliar'))">reavaliar</button></td>
            </tr>`;
          }).join("") || '<tr><td colspan="8" class="muted">Nenhum card <code>iris/prioridade-total</code> sincronizado ainda. Clique em “Sincronizar Jira &amp; Odisseu”.</td></tr>'}
        </table></div>
      </div>

      ${diag.diagnostico ? `<div class="card" style="margin-bottom:12px">
        <h3>🧠 Último Diagnóstico IA da Íris <span class="muted small"><code>${esc(diag.modelo || "-")}</code> · ${ago(diag.quando)}</span></h3>
        <div style="margin:6px 0">${esc(diag.diagnostico)}</div>
        ${(diag.acoes_imediatas || []).length ? `<ul class="small" style="margin:6px 0 0 18px">${diag.acoes_imediatas.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      </div>` : ""}

      <div class="card" style="margin-bottom:12px">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <div>
            <h3 style="margin:0">🏆 Avaliação Completa: 100 Métricas Exclusivas da Íris (${metricasFilt.length}/${todasMetricas.length || 100})</h3>
            <div class="muted small">10 Dimensões (IR01–IR10 x 10 indicadores cada = IRI-001..IRI-100)</div>
          </div>
          <div class="row" style="margin-top:0">
            <input placeholder="Filtrar métrica (IRI-001, Zeus, SLA...)" value="${esc(f.q)}" onchange="window._irisFiltro.q=this.value;render(true)" style="min-width:210px">
            <select onchange="window._irisFiltro.st=this.value;render(true)">
              ${[["", "Todos status"], ["ok", "🟢 OK"], ["warn", "🟡 Warn"], ["bad", "🔴 Bad"]].map(([val, lbl]) => `<option value="${val}" ${f.st === val ? "selected" : ""}>${lbl}</option>`).join("")}
            </select>
            ${f.dim || f.st || f.q ? `<button class="small" onclick="window._irisFiltro={dim:'',st:'',q:''};render(true)">Limpar filtros</button>` : ""}
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:8px;margin:10px 0">
          ${(mat.dimensoes || []).map((dm) => {
            const cDim = corPct(dm.nota_pct, 80, 50);
            const ativo = f.dim === dm.id;
            return `<div onclick="window._irisFiltro.dim=(window._irisFiltro.dim==='${dm.id}'?'':'${dm.id}');render(true)"
              style="cursor:pointer;padding:8px 10px;border:1px solid ${ativo ? "var(--accent)" : "var(--line)"};border-left:4px solid ${cDim};border-radius:8px;background:${ativo ? "rgba(56,189,248,.08)" : "var(--bg)"}">
              <div class="small"><b>${esc(dm.nome)}</b></div>
              <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:4px">
                <b style="color:${cDim};font-size:16px">${dm.nota_pct}%</b>
                <span class="muted small">${dm.ok}/${dm.total} OK</span>
              </div>
            </div>`;
          }).join("")}
        </div>

        ${(mat.alavancas || []).length ? `<div class="small" style="margin:8px 0;padding:8px 10px;border:1px dashed var(--warn);border-radius:8px">
          <b>🎯 Alavancas prioritárias para subir o nível:</b>
          ${mat.alavancas.slice(0, 5).map((a) => `<span class="chip">${esc(a.codigo)}: ${esc(a.nome)} → ${esc(a.como_subir)}</span>`).join(" ")}
        </div>` : ""}

        <div class="tbl" style="max-height:48vh"><table>
          <tr><th>Código</th><th>Dim</th><th>Métrica</th><th>Valor</th><th>Meta</th><th>Status</th><th>Como subir / O que é</th></tr>
          ${metricasFilt.map((m) => `<tr>
            <td><code>${esc(m.codigo)}</code></td>
            <td><span class="chip">${esc(m.dimensao)}</span></td>
            <td class="small"><b>${esc(m.nome)}</b><div class="muted small">${esc(m.o_que_e || "")}</div></td>
            <td class="small"><b>${esc(m.valor)}</b></td>
            <td class="small muted">${esc(m.meta)}</td>
            <td>${badgeStatus(m.status)}</td>
            <td class="small">${m.status === "ok" ? `<span style="color:var(--ok)">✓ Meta atendida</span>` : esc(m.como_subir || m.por_que_importa || "-")}</td>
          </tr>`).join("") || '<tr><td colspan="7" class="muted">Nenhuma métrica corresponde ao filtro atual.</td></tr>'}
        </table></div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div class="card">
          <h3>⚡ Ações recentes da Íris (${(d.acoes || []).length})</h3>
          <div class="tbl" style="max-height:28vh"><table>
            <tr><th>Tipo</th><th>Alvo</th><th>Ação tomada</th><th>Quando</th></tr>
            ${(d.acoes || []).slice(0, 20).map((a) => `<tr>
              <td class="small"><span class="chip">${esc(a.tipo)}</span></td>
              <td class="small">${linkKey(a.alvo || "-")}</td>
              <td class="small">${esc(a.acao_tomada || a.detalhe || "-")}</td>
              <td class="small muted">${ago(a.atualizado_em || a.criado_em)}</td>
            </tr>`).join("") || '<tr><td colspan="4" class="muted">Sem ações registradas ainda.</td></tr>'}
          </table></div>
        </div>
        <div class="card">
          <h3>📋 Delegações Íris → N2 (${(d.delegacoes || []).length})</h3>
          <div class="tbl" style="max-height:28vh"><table>
            <tr><th>Prioridade</th><th>Status</th><th>Tarefa</th><th>Quando</th></tr>
            ${(d.delegacoes || []).slice(0, 20).map((x) => `<tr>
              <td class="small"><span class="chip">${esc(x.prioridade)}</span></td>
              <td class="small">${badgeStatus(x.status)}</td>
              <td class="small"><b>${esc(x.titulo)}</b><div class="muted small">${esc(x.acao_pedida || "")}</div></td>
              <td class="small muted">${ago(x.atualizado_em)}</td>
            </tr>`).join("") || '<tr><td colspan="4" class="muted">Nenhuma delegação N2 aberta pela Íris.</td></tr>'}
          </table></div>
        </div>
      </div>
    `;
  };
})();
