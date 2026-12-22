// Aba Ω Ômega: Maturidade Superior (0-100%), Grafo Ponderado de Amarrações (nó proporcional ao peso) & Auto-Entrada.
// Usa helpers globais do panel.html: api, post, act, esc, ago, toast, go, render.
(function () {
  const corPct = (v) => (v == null ? "var(--muted)" : v >= 80 ? "#22c55e" : v >= 60 ? "#38bdf8" : v >= 40 ? "#f59e0b" : "#ef4444");
  const corCss = (v) => (v == null ? "var(--muted)" : v >= 75 ? "var(--ok)" : v >= 50 ? "var(--warn)" : "var(--bad)");
  const TIPO_COR = {
    compoe: "#475569",
    cobra: "#f59e0b",
    alimenta: "#38bdf8",
    depende: "#818cf8",
    protege: "#22c55e",
    socorre: "#06b6d4",
    escala: "#a855f7",
  };
  const TIPO_LABEL = {
    compoe: "compõe peso",
    cobra: "cobra / fiscaliza",
    alimenta: "alimenta dados",
    depende: "depende de",
    protege: "protege",
    socorre: "socorre / cura",
    escala: "escala N2/N3",
  };

  window._om = window._om || {
    sel: "cerbero",
    hover: null,
    modoGrafo: "agentes", // agentes | metricas_global | metricas_entidade
    modoAresta: "todas", // todas | foco | cruzadas | compoe
    pilarFiltro: "",
    detalhes: {},
    fDim: "",
    fSt: "",
    fQ: "",
    mostrarForm: false,
    metFiltro: "todas", // todas | criticas | falhando | verdes
    metLimite: 120,
    metDim: "",
    metTam: "peso", // peso | alavanca
    metSel: null,
    grafoMetCache: {},
  };

  function layoutGrafo(data) {
    const cx = 600, cy = 335;
    const grafo = data.grafo || { nos: [], arestas: [] };
    const nos = grafo.nos || [];
    const pilares = nos.filter((n) => n.tipo === "pilar");
    const agentes = nos.filter((n) => n.tipo === "agente");
    const pos = { omega: { x: cx, y: cy } };

    const porPilar = {};
    pilares.forEach((p) => { porPilar[p.pilar_id || p.pilar] = []; });
    agentes.forEach((a) => {
      if (!porPilar[a.pilar]) porPilar[a.pilar] = [];
      porPilar[a.pilar].push(a);
    });

    // Posiciona cada pilar ao redor do Ω Ômega e seus agentes em arcos ordenados por peso (sem colisão)
    const nPil = Math.max(1, pilares.length);
    const setorBase = (2 * Math.PI) / nPil;
    pilares.forEach((p, idx) => {
      const pid = p.pilar_id || p.pilar;
      const angPil = -Math.PI / 2 + idx * setorBase;
      const rPil = 158;
      pos[p.id] = { x: cx + Math.cos(angPil) * rPil, y: cy + Math.sin(angPil) * rPil };

      const filhos = (porPilar[pid] || []).slice().sort((a, b) => b.peso_global_pct - a.peso_global_pct);
      const nf = filhos.length;
      const span = setorBase * 0.86;
      filhos.forEach((ag, j) => {
        const frac = nf === 1 ? 0.5 : j / (nf - 1);
        const ang = angPil - span / 2 + frac * span;
        // Alterna dois anéis quando há >= 4 agentes no mesmo pilar para garantir folga entre nós grandes
        const anel = nf >= 4 ? (j % 2 === 0 ? 285 : 352) : 308;
        pos[ag.id] = {
          x: Math.max(54, Math.min(1146, cx + Math.cos(ang) * anel * 1.32)),
          y: Math.max(52, Math.min(618, cy + Math.sin(ang) * anel * 0.82)),
        };
      });
    });
    return { pos, nos, arestas: grafo.arestas || [] };
  }

  function renderSvgGrafo(data) {
    const st = window._om;
    const { pos, nos, arestas } = layoutGrafo(data);
    const focoId = st.hover || st.sel;
    const filtroPilar = st.pilarFiltro;

    const noVisivel = (n) => !filtroPilar || n.id === "omega" || n.pilar === filtroPilar || n.pilar_id === filtroPilar;
    const nosById = Object.fromEntries(nos.map((n) => [n.id, n]));

    const edgesFiltradas = arestas.filter((a) => {
      if (st.modoAresta === "compoe" && a.tipo !== "compoe") return false;
      if (st.modoAresta === "cruzadas" && a.tipo === "compoe") return false;
      if (st.modoAresta === "foco" && focoId && a.de !== focoId && a.para !== focoId) return false;
      const nA = nosById[a.de], nB = nosById[a.para];
      if (!nA || !nB) return false;
      if (filtroPilar && (!noVisivel(nA) || !noVisivel(nB))) return false;
      return true;
    });

    const linesSvg = edgesFiltradas.map((a, i) => {
      const p1 = pos[a.de], p2 = pos[a.para];
      const n1 = nosById[a.de], n2 = nosById[a.para];
      if (!p1 || !p2 || !n1 || !n2) return "";
      const dx = p2.x - p1.x, dy = p2.y - p1.y, d = Math.hypot(dx, dy) || 1;
      const ux = dx / d, uy = dy / d;
      const x1 = p1.x + ux * (n1.raio + 2), y1 = p1.y + uy * (n1.raio + 2);
      const x2 = p2.x - ux * (n2.raio + 6), y2 = p2.y - uy * (n2.raio + 6);
      const curv = a.tipo === "compoe" ? 0 : (i % 2 ? -1 : 1) * Math.min(48, d * 0.14);
      const mx = (x1 + x2) / 2 - uy * curv, my = (y1 + y2) / 2 + ux * curv;
      const conectadoAoFoco = !focoId || a.de === focoId || a.para === focoId;
      const cor = TIPO_COR[a.tipo] || "#64748b";
      const op = a.tipo === "compoe"
        ? (conectadoAoFoco ? 0.55 : 0.12)
        : (conectadoAoFoco ? 0.9 : 0.16);
      const sw = a.tipo === "compoe"
        ? Math.max(1.2, Math.min(6, (a.forca || 1.5)))
        : Math.max(1.3, Math.min(4.2, (a.forca || 2) * 0.72));
      const dash = a.tipo === "compoe" ? "" : (a.tipo === "escala" ? "5 4" : "");
      return `<path d="M${x1.toFixed(1)},${y1.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" `
        + `fill="none" stroke="${cor}" stroke-opacity="${op}" stroke-width="${sw.toFixed(1)}" `
        + `${dash ? `stroke-dasharray="${dash}"` : ""} ${a.tipo !== "compoe" ? 'marker-end="url(#omArr)"' : ""}>`
        + `<title>${esc(a.de)} → ${esc(a.para)} [${esc(TIPO_LABEL[a.tipo] || a.tipo)}]: ${esc(a.rotulo)}${a.dim_de ? ` (${esc(a.dim_de)} → ${esc(a.dim_para)})` : ""}</title></path>`;
    }).join("");

    const vizinhos = new Set();
    if (focoId) {
      arestas.forEach((a) => {
        if (a.de === focoId) vizinhos.add(a.para);
        if (a.para === focoId) vizinhos.add(a.de);
      });
    }

    const nodesSvg = nos.filter(noVisivel).map((n) => {
      const p = pos[n.id];
      if (!p) return "";
      const r = Number(n.raio || 18);
      const ativo = n.id === st.sel;
      const ligado = !focoId || n.id === focoId || vizinhos.has(n.id);
      const corBorda = ativo ? "#38bdf8" : corPct(n.nota_pct);
      const op = ligado ? 1.0 : 0.3;
      const nomeCurto = n.tipo === "omega" ? "Ω Ômega"
        : (n.nome || n.id).replace(/\s*\([^)]*\)/, "").slice(0, 14);
      const subTxt = n.tipo === "omega"
        ? `${n.nota_pct}% · 100%`
        : `${n.nota_pct}% · p:${n.peso_global_pct}%`;
      const lblY = p.y + r + 12;

      return `<g style="cursor:pointer;opacity:${op};transition:opacity .15s" `
        + `onclick="omSelecionar('${esc(n.id)}')">`
        + `<title>${esc(n.icone || "")} ${esc(n.nome)}&#10;Peso em Ω Ômega: ${n.peso_global_pct}% (Raio ${r}px)&#10;Maturidade: ${n.nota_pct}% (${n.metricas_ok}/${n.total_metricas} métricas)&#10;Nível: ${n.nivel_int}/5 (${esc(n.nivel_nome || "")})</title>`
        + `${ativo ? `<circle cx="${p.x}" cy="${p.y}" r="${r + 5}" fill="none" stroke="#38bdf8" stroke-width="2" stroke-opacity="0.7" />` : ""}`
        + `<circle cx="${p.x}" cy="${p.y}" r="${r}" fill="${n.tipo === "omega" ? "#1e1b4b" : n.tipo === "pilar" ? "#0f172a" : "#111827"}" `
        + `stroke="${corBorda}" stroke-width="${ativo ? 3.5 : n.tipo === "omega" ? 4 : 2.3}" />`
        + `<text x="${p.x}" y="${p.y + (n.tipo === "omega" ? -4 : 1)}" text-anchor="middle" dominant-baseline="middle" font-size="${Math.max(12, Math.min(24, Math.round(r * 0.72)))}" fill="#f8fafc">${n.tipo === "omega" ? "Ω" : esc(n.icone || "🤖")}</text>`
        + `${n.tipo === "omega" ? `<text x="${p.x}" y="${p.y + 18}" text-anchor="middle" font-size="12" font-weight="800" fill="${corBorda}">${n.nota_pct}%</text>` : ""}`
        + `${n.auto_registrado ? `<circle cx="${p.x + r * 0.72}" cy="${p.y - r * 0.72}" r="5.5" fill="#a855f7" stroke="#090d16" stroke-width="1.5" />` : ""}`
        + `<text x="${p.x}" y="${lblY}" text-anchor="middle" font-size="${n.tipo === "pilar" ? 11 : 10}" font-weight="700" fill="#e2e8f0" font-family="-apple-system,sans-serif">${esc(nomeCurto)}</text>`
        + `<text x="${p.x}" y="${lblY + 11}" text-anchor="middle" font-size="9" fill="${corBorda}" font-family="ui-monospace,Menlo,monospace">${esc(subTxt)}</text>`
        + `</g>`;
    }).join("");

    return `<svg viewBox="0 0 1200 670" style="width:100%;min-width:860px;height:auto;display:block;background:radial-gradient(circle at 50% 50%, #111827 0%, #090d16 100%);border-radius:12px">
      <defs>
        <marker id="omArr" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,1 L10,5 L0,9 z" fill="#94a3b8" />
        </marker>
      </defs>
      ${linesSvg}
      ${nodesSvg}
    </svg>`;
  }

  function layoutGrafoMetricas(gm) {
    const cx = 600, cy = 360;
    const nos = gm.nos || [];
    const arestas = gm.arestas || [];
    const pos = {};
    const hubs = gm.escopo === "entidade"
      ? nos.filter((n) => n.tipo === "dimensao")
      : nos.filter((n) => n.tipo === "agente");
    const raiz = gm.escopo === "entidade"
      ? nos.find((n) => n.tipo === "agente")
      : nos.find((n) => n.tipo === "omega");
    if (raiz) pos[raiz.id] = { x: cx, y: cy };

    const metsInt = nos.filter((n) => n.tipo === "metrica" && !n.externa);
    const metsExt = nos.filter((n) => n.tipo === "metrica" && n.externa);

    const nHub = Math.max(1, hubs.length);
    const setorBase = (2 * Math.PI) / nHub;
    const angHubMap = {};
    const porHub = {};
    hubs.forEach((h) => { porHub[h.id] = []; });

    metsInt.forEach((m) => {
      const hid = gm.escopo === "entidade" ? `dim:${gm.entidade_id}:${m.dimensao}` : m.entidade_id;
      if (!porHub[hid]) porHub[hid] = [];
      porHub[hid].push(m);
    });

    const totalInt = metsInt.length;
    const nBandas = totalInt > 240 ? 4 : (totalInt > 70 ? 2 : 1);
    const raiosBanda = nBandas === 4 ? [220, 275, 330, 385] : (nBandas === 2 ? [255, 342] : [295]);

    hubs.forEach((h, idx) => {
      const ang = -Math.PI / 2 + idx * setorBase;
      angHubMap[h.id] = ang;
      pos[h.id] = {
        x: Math.max(85, Math.min(1115, cx + Math.cos(ang) * 185)),
        y: Math.max(70, Math.min(650, cy + Math.sin(ang) * 126)),
      };
      const filhos = (porHub[h.id] || []).slice().sort((a, b) => (a.ok === b.ok ? (a.codigo || "").localeCompare(b.codigo || "") : a.ok ? 1 : -1));
      const nf = filhos.length;
      const span = Math.max(0.18, setorBase * 0.88);
      filhos.forEach((m, j) => {
        const banda = j % nBandas;
        const naBanda = Math.max(1, Math.ceil((nf - banda) / nBandas));
        const posNaBanda = Math.floor(j / nBandas);
        const frac = naBanda === 1 ? 0.5 : posNaBanda / (naBanda - 1);
        const angM = ang - span / 2 + frac * span;
        const rad = raiosBanda[banda];
        pos[m.id] = {
          x: Math.max(36, Math.min(1164, cx + Math.cos(angM) * rad * 1.42)),
          y: Math.max(34, Math.min(682, cy + Math.sin(angM) * rad * 0.86)),
        };
      });
    });

    // Métricas externas parceiras ficam na órbita externa mais próxima da dimensão conectada
    const angPadrao = [];
    metsExt.forEach((m, idx) => {
      const aLig = arestas.find((a) => (a.de === m.id || a.para === m.id) && a.tipo !== "compoe");
      const peerId = aLig ? (aLig.de === m.id ? aLig.para : aLig.de) : null;
      const pPeer = peerId && pos[peerId];
      let angE = pPeer ? Math.atan2(pPeer.y - cy, pPeer.x - cx) : (-Math.PI / 2 + (idx / Math.max(1, metsExt.length)) * 2 * Math.PI);
      while (angPadrao.some((x) => Math.abs(Math.atan2(Math.sin(x - angE), Math.cos(x - angE))) < 0.19)) {
        angE += 0.21;
      }
      angPadrao.push(angE);
      pos[m.id] = {
        x: Math.max(44, Math.min(1156, cx + Math.cos(angE) * 538)),
        y: Math.max(40, Math.min(680, cy + Math.sin(angE) * 316)),
      };
    });

    return { pos, nos, arestas };
  }

  function renderSvgGrafoMetricas(gm) {
    const st = window._om;
    const { pos, nos, arestas } = layoutGrafoMetricas(gm);
    const nosById = Object.fromEntries(nos.map((n) => [n.id, n]));
    const metNos = nos.filter((n) => n.tipo === "metrica");
    const focoId = (st.metSel && nosById[st.metSel]) ? st.metSel : null;
    const usarAlav = st.metTam === "alavanca";
    const raioNo = (n) => (n.tipo === "metrica" ? Number((usarAlav ? n.raio_alavanca : n.raio) || 10) : Number(n.raio || 18));

    const vizinhos = new Set();
    if (focoId) {
      arestas.forEach((a) => {
        if (a.de === focoId) vizinhos.add(a.para);
        if (a.para === focoId) vizinhos.add(a.de);
      });
    }

    const edgesFiltradas = arestas.filter((a) => {
      if (st.modoAresta === "compoe" && a.tipo !== "compoe") return false;
      if (st.modoAresta === "cruzadas" && a.tipo === "compoe") return false;
      if (st.modoAresta === "foco" && focoId && a.de !== focoId && a.para !== focoId) return false;
      return Boolean(pos[a.de] && pos[a.para] && nosById[a.de] && nosById[a.para]);
    });

    const linesSvg = edgesFiltradas.map((a, i) => {
      const p1 = pos[a.de], p2 = pos[a.para];
      const n1 = nosById[a.de], n2 = nosById[a.para];
      const r1 = raioNo(n1), r2 = raioNo(n2);
      const dx = p2.x - p1.x, dy = p2.y - p1.y, d = Math.hypot(dx, dy) || 1;
      const ux = dx / d, uy = dy / d;
      const x1 = p1.x + ux * (r1 + 1.5), y1 = p1.y + uy * (r1 + 1.5);
      const x2 = p2.x - ux * (r2 + 5), y2 = p2.y - uy * (r2 + 5);
      const cruz = a.tipo !== "compoe";
      const curv = cruz ? ((i % 2 ? -1 : 1) * Math.min(54, d * 0.16)) : 0;
      const mx = (x1 + x2) / 2 - uy * curv, my = (y1 + y2) / 2 + ux * curv;
      const ligadoFoco = !focoId || a.de === focoId || a.para === focoId;
      const cor = cruz ? (TIPO_COR[a.tipo] || "#38bdf8") : (n1.status === "bad" ? "#ef4444" : "#334155");
      const op = cruz ? (ligadoFoco ? 0.92 : 0.15) : (ligadoFoco ? (focoId ? 0.65 : 0.28) : 0.08);
      const sw = cruz ? Math.max(1.4, Math.min(3.6, (a.forca || 2.5) * 0.68)) : (n1.status === "bad" && ligadoFoco ? 1.3 : 0.85);
      return `<path d="M${x1.toFixed(1)},${y1.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" `
        + `fill="none" stroke="${cor}" stroke-opacity="${op}" stroke-width="${sw.toFixed(1)}" `
        + `${cruz ? 'marker-end="url(#omArr)"' : ""}${a.tipo === "escala" ? ' stroke-dasharray="5 3"' : ""}>`
        + `<title>${esc(a.de)} → ${esc(a.para)}: ${esc(a.rotulo)}</title></path>`;
    }).join("");

    const mostrarLabelMetricas = metNos.length <= 135;
    const nodesSvg = nos.map((n) => {
      const p = pos[n.id];
      if (!p) return "";
      const r = raioNo(n);
      const ligado = !focoId || n.id === focoId || vizinhos.has(n.id);
      const op = ligado ? 1.0 : 0.26;
      const ativo = n.id === focoId;

      if (n.tipo !== "metrica") {
        const corBorda = n.cor || corPct(n.nota_pct);
        const lbl = n.tipo === "omega" ? "Ω Ômega"
          : (n.tipo === "dimensao" ? n.dimensao_id : (n.nome || n.id).replace(/\s*\([^)]*\)/, "").slice(0, 14));
        const clickJs = n.tipo === "agente"
          ? `omFocarAgenteNoGrafo('${esc(n.id)}')`
          : (n.tipo === "dimensao" ? `omFiltrarDimGrafo('${esc(n.dimensao_id)}')` : "");
        return `<g ${clickJs ? `style="cursor:pointer;opacity:${op}" onclick="${clickJs}"` : `style="opacity:${op}"`}>`
          + `<title>${esc(n.nome)}&#10;Peso Ω: ${n.peso_global_pct}%&#10;Maturidade: ${n.nota_pct}% (${n.metricas_ok}/${n.total_metricas})</title>`
          + `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r}" fill="#0f172a" stroke="${corBorda}" stroke-width="${n.tipo === "omega" ? 3.5 : 2.2}" />`
          + `<text x="${p.x.toFixed(1)}" y="${(p.y + 1).toFixed(1)}" text-anchor="middle" dominant-baseline="middle" font-size="${Math.max(10, Math.min(20, Math.round(r * 0.66)))}" fill="#f8fafc">${n.tipo === "omega" ? "Ω" : (n.tipo === "dimensao" ? esc(n.dimensao_id) : esc(n.icone || "🤖"))}</text>`
          + `<text x="${p.x.toFixed(1)}" y="${(p.y + r + 11).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#e2e8f0">${esc(lbl)}</text>`
          + `</g>`;
      }

      const corStatus = n.status === "ok" ? "#22c55e" : (n.status === "warn" ? "#f59e0b" : "#ef4444");
      const corBorda = ativo ? "#38bdf8" : corStatus;
      const showLbl = ativo || vizinhos.has(n.id) || n.externa || !n.ok || mostrarLabelMetricas;
      return `<g style="cursor:pointer;opacity:${op}" onclick="omSelecionarMetrica('${esc(n.id)}')">`
        + `<title>${esc(n.codigo)} — ${esc(n.nome)}&#10;${esc(n.entidade_icone || "")} ${esc(n.entidade_nome)} · Dim ${esc(n.dimensao)}${n.externa ? " (parceira externa)" : ""}&#10;Valor: ${esc(n.valor)} | Meta: ${esc(n.meta)}&#10;Peso em Ω Ômega: ${Number(n.peso_global_pct).toFixed(4)}% (Raio ${r}px)&#10;Ganho se subir: +${Number(n.ganho_max_omega_pct || 0).toFixed(4)}%</title>`
        + `${ativo ? `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r + 4.5}" fill="none" stroke="#38bdf8" stroke-width="2" />` : ""}`
        + `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r}" fill="${n.externa ? "#1e1b4b" : (n.ok ? "#0b1926" : "#261015")}" `
        + `stroke="${corBorda}" stroke-width="${ativo ? 3 : (!n.ok ? 2.2 : 1.5)}" ${n.externa ? 'stroke-dasharray="3 2"' : ""} />`
        + (showLbl
          ? `<text x="${p.x.toFixed(1)}" y="${(p.y + 0.5).toFixed(1)}" text-anchor="middle" dominant-baseline="middle" font-size="${r >= 13 ? 7.8 : 6.8}" font-weight="700" fill="${ativo ? "#38bdf8" : (n.ok ? "#cbd5e1" : "#fca5a5")}" font-family="ui-monospace,Menlo,monospace">${esc(n.codigo)}</text>`
          : "")
        + `</g>`;
    }).join("");

    return `<svg viewBox="0 0 1200 720" style="width:100%;min-width:860px;height:auto;display:block;background:radial-gradient(circle at 50% 50%, #111827 0%, #090d16 100%);border-radius:12px">
      <defs>
        <marker id="omArr" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0,1 L10,5 L0,9 z" fill="#94a3b8" />
        </marker>
      </defs>
      ${linesSvg}
      ${nodesSvg}
    </svg>`;
  }

  function renderSubgrafoDimensoes(det) {
    const ent = det.entidade || {};
    const dims = ent.dimensoes || [];
    const arestas = det.arestas || [];
    // Se for o Tártaro (70 dimensões), agrupa visualmente pelas primeiras 14 ou mostra 10 primeiros blocos + resumo
    const mostra = dims.length > 16 ? dims.slice(0, 14) : dims;
    const cx = 520, cy = 140;
    const svgDims = mostra.map((d, idx) => {
      const ang = -Math.PI + (idx / Math.max(1, mostra.length - 1)) * Math.PI;
      const rx = mostra.length > 1 ? cx + Math.cos(ang) * 400 : cx;
      const ry = 225 - Math.abs(Math.sin(ang)) * 45;
      const rd = Math.max(14, Math.min(26, 12 + Math.sqrt(Number(d.peso_global_pct || 0.2)) * 18));
      const c = corPct(d.nota_pct);
      const selD = window._om.fDim === d.id;
      return `<line x1="${cx}" y1="${cy - 45}" x2="${rx}" y2="${ry}" stroke="${c}" stroke-opacity="0.55" stroke-width="${Math.max(1.2, Math.sqrt(d.peso_global_pct || 0.2) * 2.5)}" />`
        + `<g style="cursor:pointer" onclick="window._om.fDim=(window._om.fDim==='${esc(d.id)}'?'':'${esc(d.id)}');render(true)">`
        + `<circle cx="${rx}" cy="${ry}" r="${rd}" fill="#0f172a" stroke="${selD ? "#38bdf8" : c}" stroke-width="${selD ? 3 : 2}" />`
        + `<text x="${rx}" y="${ry + 2}" text-anchor="middle" dominant-baseline="middle" font-size="10" font-weight="700" fill="#f8fafc">${esc(d.id)}</text>`
        + `<text x="${rx}" y="${ry + rd + 12}" text-anchor="middle" font-size="9.5" fill="${c}">${d.nota_pct}% · ${Number(d.peso_global_pct || 0).toFixed(2)}%</text>`
        + `</g>`;
    }).join("");
    const corEnt = corPct(ent.nota_pct);
    return `<div style="overflow-x:auto;margin-top:8px;background:#090d16;border:1px solid var(--line);border-radius:10px;padding:6px">
      <div class="row" style="justify-content:space-between;margin:0 4px 4px">
        <span class="muted small">Subgrafo por dimensões (clique numa dimensão para filtrar a tabela ou abra o grafo completo pelas métricas):</span>
        <button class="small primary" onclick="omAbrirGrafoMetricasEntidade('${esc(ent.id)}')">🔬 Ver grafo das ${ent.total_metricas} métricas de ${esc(ent.nome)} ↑</button>
      </div>
      <svg viewBox="0 0 1040 275" style="width:100%;min-width:740px;height:auto;display:block">
        ${svgDims}
        <circle cx="${cx}" cy="${cy - 45}" r="36" fill="#111827" stroke="${corEnt}" stroke-width="3.2" />
        <text x="${cx}" y="${cy - 52}" text-anchor="middle" font-size="18">${esc(ent.icone || "🤖")}</text>
        <text x="${cx}" y="${cy - 34}" text-anchor="middle" font-size="11" font-weight="700" fill="#f8fafc">${esc(ent.prefixo || "")} · ${ent.nota_pct}%</text>
        <text x="${cx}" y="${cy + 3}" text-anchor="middle" font-size="10" fill="#94a3b8">${esc(ent.nome)} (peso ${ent.peso_global_pct}% em Ω · ${arestas.length} amarrações)</text>
      </svg>
    </div>`;
  }

  window.omSetModoGrafo = function (modo) {
    window._om.modoGrafo = modo;
    window._om.metSel = null;
    if (modo !== "metricas_entidade") window._om.metDim = "";
    render(true);
  };

  window.omAbrirGrafoMetricasEntidade = async function (eid, dim) {
    window._om.sel = eid;
    window._om.modoGrafo = "metricas_entidade";
    window._om.metDim = dim || "";
    window._om.metSel = null;
    if (!window._om.metLimite || window._om.metLimite < 100) window._om.metLimite = 120;
    if (!window._om.detalhes[eid]) {
      try {
        window._om.detalhes[eid] = await api(`/v1/admin/omega/agente/${encodeURIComponent(eid)}`);
      } catch (e) {}
    }
    render(true);
    const el = document.getElementById("omGrafoCard");
    if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  window.omFocarAgenteNoGrafo = async function (eid) {
    if (!eid) return;
    if (window._om.modoGrafo === "metricas_global") {
      await omSelecionar(eid);
      window._om.modoGrafo = "metricas_entidade";
      window._om.metDim = "";
      window._om.metSel = null;
      render(true);
    }
  };

  window.omFiltrarDimGrafo = function (dim) {
    window._om.metDim = window._om.metDim === dim ? "" : dim;
    window._om.metSel = null;
    render(true);
  };

  window.omSelecionarMetrica = function (id) {
    window._om.metSel = window._om.metSel === id ? null : id;
    render(true);
  };

  window.omSelecionar = async function (id) {
    if (!id || id === "omega" || id.startsWith("pilar:")) {
      window._om.pilarFiltro = id && id.startsWith("pilar:") ? (window._om.pilarFiltro === id.slice(6) ? "" : id.slice(6)) : "";
      render(true);
      return;
    }
    window._om.sel = id;
    window._om.fDim = "";
    window._om.metDim = "";
    window._om.metSel = null;
    if (!window._om.detalhes[id]) {
      try {
        window._om.detalhes[id] = await api(`/v1/admin/omega/agente/${encodeURIComponent(id)}`);
      } catch (e) {
        toast("Ômega: " + e.message);
      }
    }
    render(true);
  };

  window.omRegistrarAgente = async function (ev) {
    ev.preventDefault();
    const id = (document.getElementById("omNewId").value || "").trim();
    const nome = (document.getElementById("omNewNome").value || "").trim();
    const icone = (document.getElementById("omNewIco").value || "🤖").trim();
    const pilar = document.getElementById("omNewPilar").value || "escalonamento_superior";
    const crit = Number(document.getElementById("omNewCrit").value || 4.0);
    if (!id) { toast("Informe o identificador do agente."); return; }
    try {
      const r = await post("/v1/admin/omega/agentes", { id, nome: nome || id, icone, pilar, criticidade: crit });
      window._om.mostrarForm = false;
      window._om.sel = r.registrado.id;
      delete window._om.detalhes[r.registrado.id];
      window._om.grafoMetCache = {};
      toast(`Agente ${r.registrado.nome} embarcado em Ω Ômega com ${r.entidade.total_metricas} métricas.`);
      render();
    } catch (e) {
      toast("Erro ao registrar agente: " + e.message);
    }
  };

  // ---------------------------------------------------------------- Métricas de resultado
  const RES_COR = { verde: "var(--ok)", amarelo: "var(--warn)", vermelho: "var(--bad)" };
  const RES_ACAO = { tartaro: "🌋 alerta no Tártaro", delegacao: "📨 delega para", bloqueio: "⛔ bloqueia downloads opcionais" };

  function resLinha(m) {
    const cor = RES_COR[m.semaforo] || "var(--muted)";
    const t = m.tendencia || {};
    const seta = { subindo: "↑ subindo", descendo: "↓ descendo", estavel: "→ estável" }[t.direcao] || "—";
    const corT = t.melhorou === true ? "var(--ok)" : t.melhorou === false ? "var(--bad)" : "var(--muted)";
    const acao = (RES_ACAO[m.consequencia] || esc(m.consequencia)) + (m.consequencia === "delegacao" ? " " + esc(m.guardiao) : "");
    const ep = m.episodio;
    return `<tr>
      <td><b>${esc(m.nome)}</b><div class="muted" style="font-size:11px">${esc(m.motivo || m.detalhe || m.porque)}</div></td>
      <td style="white-space:nowrap"><span style="color:${cor}">●</span> ${esc(m.semaforo || "sem dados")}</td>
      <td>${esc(m.texto)}</td>
      <td class="muted">${esc(m.meta_texto)}</td>
      <td class="muted">${esc(m.janela)}</td>
      <td style="color:${corT};white-space:nowrap" title="${esc(t.texto || "")}">${seta}</td>
      <td>${acao}${ep ? `<div class="muted" style="font-size:11px">aplicada ${ago(ep.aberto_em)}</div>` : ""}</td>
    </tr>`;
  }

  function resSecao(r) {
    if (!r) return `<div class="card"><h3>🎯 Métricas de resultado</h3><div class="muted">Não consegui ler as métricas agora.</div></div>`;
    return `<div class="card" id="omResultados" style="margin-top:12px">
      <h3>🎯 Métricas de resultado</h3>
      <div class="muted" style="margin-bottom:8px">O que cada semideus entrega, quanto custa e o que acontece quando sai da meta.
        <b>${r.verde}</b> verdes · <b>${r.amarelo}</b> amarelas · <b>${r.vermelho}</b> vermelhas · <b>${r.sem_dados}</b> sem dados ainda · medido ${ago(r.calculado_em)}</div>
      ${r.semideuses.map((g) => `<h4 style="margin:14px 0 4px">${esc(g.icone)} ${esc(g.nome)} <span class="muted">${esc(g.app)}</span></h4>
        <div class="tbl"><table><thead><tr><th>Métrica</th><th>Semáforo</th><th>Valor</th><th>Meta</th><th>Janela</th><th>Tendência</th><th>Fora da meta</th></tr></thead>
        <tbody>${g.metricas.map(resLinha).join("")}</tbody></table></div>`).join("")}
    </div>`;
  }

  window.VIEW_OMEGA = async function (v) {
    const st = window._om;
    const [data, audNem, resultados] = await Promise.all([
      api("/v1/admin/omega"),
      api("/v1/admin/nemesis/auditoria-metricas").catch(() => null),
      api("/v1/admin/resultados").catch(() => null),
    ]);
    if (st.sel && !st.detalhes[st.sel] && (data.ranking || []).some((r) => r.id === st.sel)) {
      try {
        st.detalhes[st.sel] = await api(`/v1/admin/omega/agente/${encodeURIComponent(st.sel)}`);
      } catch (e) {}
    }

    let gmData = null;
    if (st.modoGrafo !== "agentes") {
      const qs = new URLSearchParams();
      if (st.modoGrafo === "metricas_entidade" && st.sel) qs.set("entidade_id", st.sel);
      else if (st.pilarFiltro) qs.set("pilar", st.pilarFiltro);
      if (st.metDim && st.modoGrafo === "metricas_entidade") qs.set("dimensao", st.metDim);
      qs.set("filtro", st.metFiltro || "todas");
      qs.set("limite", String(st.metLimite || 120));
      const cKey = `${qs.toString()}@${data.calculado_em || 0}`;
      if (st.grafoMetCache[cKey]) {
        gmData = st.grafoMetCache[cKey];
      } else {
        gmData = await api(`/v1/admin/omega/grafo-metricas?${qs.toString()}`);
        st.grafoMetCache = { [cKey]: gmData };
      }
    }

    const gmNosById = gmData ? Object.fromEntries((gmData.nos || []).map((n) => [n.id, n])) : {};
    const metInsp = gmData
      ? ((st.metSel && gmNosById[st.metSel])
        || (gmData.nos || []).find((n) => n.tipo === "metrica" && !n.ok)
        || (gmData.nos || []).find((n) => n.tipo === "metrica")
        || null)
      : null;
    const metInspArestas = (gmData && metInsp)
      ? (gmData.arestas || []).filter((a) => a.de === metInsp.id || a.para === metInsp.id)
      : [];

    const nv = data.nivel || {};
    const conf = data.auditoria_conformidade || {};
    const det = st.detalhes[st.sel] || null;
    const entSel = det ? det.entidade : null;
    const arestasSel = det ? det.arestas || [] : [];
    const fq = (st.fQ || "").trim().toLowerCase();
    const metsSel = (entSel && entSel.metricas ? entSel.metricas : []).filter((m) =>
      (!st.fDim || m.dimensao === st.fDim)
      && (!st.fSt || m.status === st.fSt)
      && (!fq || `${m.codigo} ${m.nome} ${m.dimensao} ${m.como_subir} ${m.valor}`.toLowerCase().includes(fq))
    );

    const hist = (data.historico || []).slice().reverse();
    const spark = hist.length > 1
      ? `<svg viewBox="0 0 180 34" width="180" height="34" style="vertical-align:middle"><polyline fill="none" stroke="${esc(nv.cor || "#38bdf8")}" stroke-width="2" points="${hist.map((h, i) => `${(i * 180 / (hist.length - 1)).toFixed(1)},${(32 - 30 * (Number(h.nota_pct || 0) / 100)).toFixed(1)}`).join(" ")}"/></svg>`
      : "";

    v.innerHTML = `
      <div class="card" style="margin-bottom:12px;border-top:4px solid ${esc(nv.cor || "#38bdf8")}">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <div>
            <h3 style="margin:0">Ω Ômega — Maturidade Superior do Sistema (${data.omega_pct}%)
              <span class="chip" style="color:${esc(nv.cor || "var(--accent)")};font-weight:700">${esc(nv.icone || "🏆")} Nível ${data.nivel_int}/5 · ${esc(data.nivel_nome || "")}</span>
              <span class="chip" style="color:${data.todas_com_minimo_100 ? "var(--ok)" : "var(--bad)"}">${data.todas_com_minimo_100 ? "✓" : "⚠"} ${conf.conformes ?? data.entidades_conformes_100}/${conf.entidades ?? data.total_entidades} agentes &gt;= 100 métricas</span>
              ${audNem ? `<span class="chip" style="cursor:pointer;color:${audNem.falsos_verdes === 0 && audNem.confiabilidade_pct >= 95 ? "var(--ok)" : "var(--bad)"}" onclick="go('nemesis')" title="Auditoria independente Nêmesis">⚖️ ${audNem.confiabilidade_pct}% veracidade (${audNem.falsos_verdes} fv)</span>` : ""}
            </h3>
            <div class="muted small" style="margin-top:4px">
              <b>Todas as ${data.total_metricas} métricas</b> dos ${data.total_entidades} agentes, Semideuses, Tártaro e camadas compõem Ω Ômega (soma dos pesos = <b>${data.soma_pesos_pct}%</b>). Todo novo agente ou app criado entra automaticamente.
            </div>
          </div>
          <div class="row" style="margin-top:0">
            ${spark}
            <button class="primary small" onclick="act('Recalcular Ω Ômega (${data.total_metricas} métricas)',async()=>{window._om.detalhes={};window._om.grafoMetCache={};return await post('/v1/admin/omega/recalcular')})">↻ Recalcular Ω (${data.total_metricas})</button>
            <button class="small" onclick="window._om.mostrarForm=!window._om.mostrarForm;render(true)">➕ Embarcar novo agente</button>
          </div>
        </div>
        <div style="height:10px;background:var(--chip);border-radius:999px;overflow:hidden;margin-top:10px">
          <div style="height:100%;width:${Math.min(100, Math.max(0, data.omega_pct))}%;background:${esc(nv.cor || "#38bdf8")};transition:width .3s"></div>
        </div>
        ${st.mostrarForm ? `<form onsubmit="omRegistrarAgente(event)" style="margin-top:10px;padding:10px;border:1px dashed var(--accent);border-radius:10px;background:var(--bg)">
          <div class="small" style="font-weight:700;margin-bottom:6px">➕ Auto-Entrada Imediata de Novo Agente em Ω Ômega (&gt;= 100 métricas garantidas + nós no grafo)</div>
          <div class="row" style="margin-top:0">
            <input id="omNewId" placeholder="id (ex.: apolo)" style="width:140px" required>
            <input id="omNewNome" placeholder="Nome (ex.: Apolo)" style="width:160px">
            <input id="omNewIco" placeholder="Ícone" value="☀️" style="width:65px">
            <select id="omNewPilar">${(data.pilares || []).map((p) => `<option value="${esc(p.id)}">${p.icone} ${esc(p.nome)}</option>`).join("")}</select>
            <input id="omNewCrit" type="number" step="0.5" min="0.5" max="15" value="4.5" title="Criticidade (define o peso e o tamanho do nó no grafo)" style="width:80px">
            <button class="primary small" type="submit">Embarcar agora</button>
          </div>
        </form>` : ""}
      </div>

      <div class="kpis">
        <div class="card kpi"><div class="muted small">Ω Ômega (Ponderado)</div><div class="v" style="color:${corCss(data.omega_pct)}">${data.omega_pct}%</div><div class="small muted">Média simples: ${data.media_simples_pct}%</div></div>
        <div class="card kpi"><div class="muted small">Métricas no Ecossistema</div><div class="v">${data.metricas_ok}/${data.total_metricas}</div><div class="small muted">${Math.round((data.metricas_ok / Math.max(1, data.total_metricas)) * 1000) / 10}% no verde</div></div>
        <div class="card kpi"><div class="muted small">Agentes &amp; Camadas</div><div class="v">${data.total_entidades}</div><div class="small muted">Mínimo exigido: ${data.minimo_exigido_por_agente}/agente</div></div>
        <div class="card kpi"><div class="muted small">Nós &amp; Amarrações</div><div class="v">${(data.grafo || {}).total_nos ?? 0} · ${(data.grafo || {}).total_arestas ?? 0}</div><div class="small muted">Raio visual proporcional ao peso</div></div>
        <div class="card kpi"><div class="muted small">Pior Pilar Atual</div><div class="v" style="color:${corCss((data.pior_pilar || {}).nota_pct)}">${data.pior_pilar ? `${data.pior_pilar.icone} ${data.pior_pilar.nota_pct}%` : "-"}</div><div class="small muted">${esc((data.pior_pilar || {}).nome || "-")}</div></div>
      </div>

      <div id="omGrafoCard" class="card" style="margin-bottom:12px">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <div>
            <h3 style="margin:0">🕸️ Grafo de Amarrações ${st.modoGrafo === "agentes" ? "— Agentes & Semideuses" : (st.modoGrafo === "metricas_global" ? "— Pelas Métricas (Ecossistema)" : `— Pelas Métricas (${esc((entSel || {}).nome || st.sel)})`)}
              <span class="chip">${st.modoGrafo === "agentes" ? "Tamanho do nó ∝ peso em Ω Ômega" : (st.metTam === "alavanca" ? "Tamanho ∝ ganho em Ω se subir" : "Tamanho da métrica ∝ peso em Ω Ômega")}</span>
            </h3>
            <div class="muted small">${st.modoGrafo === "agentes"
              ? "Alterne acima para enxergar o grafo pelas <b>métricas individuais</b> · Clique num agente para detalhar dimensões/métricas ou num pilar para filtrar."
              : `Exibindo <b>${(gmData || {}).total_metricas_visiveis || 0}</b> métricas (${(gmData || {}).metricas_falhando_visiveis || 0} fora da meta · ${(gmData || {}).total_amarracoes_cruzadas || 0} amarrações cruzadas entre métricas) · Clique em qualquer bolha para inspecionar.`}
            </div>
          </div>
          <div class="row" style="margin-top:0">
            <button class="small ${st.modoGrafo === "agentes" ? "primary" : ""}" onclick="omSetModoGrafo('agentes')">🕸️ Agentes &amp; Semideuses</button>
            <button class="small ${st.modoGrafo === "metricas_global" ? "primary" : ""}" onclick="omSetModoGrafo('metricas_global')">🔬 Pelas Métricas (Ecossistema)</button>
            <button class="small ${st.modoGrafo === "metricas_entidade" ? "primary" : ""}" onclick="omSetModoGrafo('metricas_entidade')">🎯 Métricas de ${esc(((entSel || {}).nome || st.sel).replace(/\s*\([^)]*\)/, ""))}</button>
          </div>
        </div>
        <div class="row" style="justify-content:space-between;margin:8px 0 6px">
          <div class="row" style="margin-top:0">
            ${[["todas", "Todas ligações"], ["foco", "Só foco"], ["cruzadas", "Só amarrações cruzadas"], ["compoe", "Só hierarquia Ω"]].map(([k, lbl]) =>
              `<button class="small ${st.modoAresta === k ? "primary" : ""}" onclick="window._om.modoAresta='${k}';render(true)">${lbl}</button>`
            ).join("")}
            ${st.pilarFiltro ? `<button class="small" onclick="window._om.pilarFiltro='';render(true)">Mostrar todos pilares</button>` : ""}
          </div>
          ${st.modoGrafo !== "agentes" ? `<div class="row" style="margin-top:0">
            ${[["todas", "Todas"], ["falhando", "🔴 Só falhando"], ["criticas", "⚡ Críticas"], ["verdes", "🟢 Verdes"]].map(([fk, fl]) =>
              `<button class="small ${st.metFiltro === fk ? "primary" : ""}" onclick="window._om.metFiltro='${fk}';window._om.metSel=null;render(true)">${fl}</button>`
            ).join("")}
            ${[80, 120, 200].concat(st.modoGrafo === "metricas_entidade" && ((entSel || {}).total_metricas || 0) > 200 ? [700] : []).map((nLim) =>
              `<button class="small ${Number(st.metLimite) === nLim ? "primary" : ""}" onclick="window._om.metLimite=${nLim};render(true)">${nLim === 700 ? "Todas (700)" : nLim}</button>`
            ).join("")}
            <button class="small ${st.metTam === "alavanca" ? "primary" : ""}" onclick="window._om.metTam=(window._om.metTam==='peso'?'alavanca':'peso');render(true)">${st.metTam === "peso" ? "📏 Raio: Peso Ω" : "🚀 Raio: Ganho Ω"}</button>
            ${st.metDim ? `<button class="small" onclick="omFiltrarDimGrafo('${esc(st.metDim)}')">Dim: ${esc(st.metDim)} ✕</button>` : ""}
          </div>` : ""}
        </div>
        <div class="row small" style="margin:4px 0 8px">
          ${Object.entries(TIPO_LABEL).map(([k, lbl]) => `<span class="chip" style="border-left:4px solid ${TIPO_COR[k]}">${lbl}</span>`).join("")}
          ${st.modoGrafo !== "agentes" ? `<span class="chip" style="border-left:4px solid #22c55e">🟢 OK</span><span class="chip" style="border-left:4px solid #ef4444">🔴 Falhando</span><span class="chip" style="border-left:4px solid #a855f7">┄ Parceira externa</span>` : `<span class="chip" style="border-left:4px solid #a855f7">★ Auto-embarcado</span>`}
        </div>
        <div style="overflow-x:auto">${st.modoGrafo === "agentes" ? renderSvgGrafo(data) : renderSvgGrafoMetricas(gmData || { nos: [], arestas: [] })}</div>
        ${(st.modoGrafo !== "agentes" && metInsp) ? `<div style="margin-top:10px;padding:10px;border:1px solid var(--line);border-left:4px solid ${metInsp.ok ? "var(--ok)" : "var(--bad)"};border-radius:8px;background:var(--bg)">
          <div class="row" style="justify-content:space-between;margin-top:0">
            <div>
              <code>${esc(metInsp.codigo)}</code> <b>${esc(metInsp.nome)}</b>
              <span class="chip">${esc(metInsp.entidade_icone || "")} ${esc(metInsp.entidade_nome)} · Dim ${esc(metInsp.dimensao)}</span>
              <span class="chip">Peso Ω: <b>${Number(metInsp.peso_global_pct || 0).toFixed(4)}%</b> (Raio ${metInsp.raio}px)</span>
              <span class="chip" style="color:${Number(metInsp.ganho_max_omega_pct || 0) > 0 ? "var(--warn)" : "var(--ok)"}">${Number(metInsp.ganho_max_omega_pct || 0) > 0 ? `Ganho Ω: +${Number(metInsp.ganho_max_omega_pct).toFixed(4)}%` : "✓ 100% na meta"}</span>
            </div>
            <div class="row" style="margin-top:0">
              ${st.modoGrafo === "metricas_global" ? `<button class="small primary" onclick="omAbrirGrafoMetricasEntidade('${esc(metInsp.entidade_id)}')">🎯 Abrir todas métricas de ${esc((metInsp.entidade_nome || metInsp.entidade_id).replace(/\s*\([^)]*\)/, ""))}</button>` : ""}
              ${metInsp.externa ? `<button class="small primary" onclick="omAbrirGrafoMetricasEntidade('${esc(metInsp.entidade_id)}')">Ir para ${esc(metInsp.entidade_nome)} →</button>` : ""}
            </div>
          </div>
          <div class="small" style="margin-top:6px">
            <b>Valor:</b> <code>${esc(metInsp.valor)}</code> · <b>Meta:</b> <code>${esc(metInsp.meta)}</code>
            ${metInsp.o_que_e ? ` · <span class="muted">${esc(metInsp.o_que_e)}</span>` : ""}
            ${!metInsp.ok && metInsp.como_subir ? `<div style="margin-top:4px;color:var(--warn)"><b>Como subir:</b> ${esc(metInsp.como_subir)}</div>` : ""}
          </div>
          ${metInspArestas.length ? `<div class="row small" style="margin-top:6px">
            <span class="muted"><b>Ligações (${metInspArestas.length}):</b></span>
            ${metInspArestas.map((a) => {
              const outro = a.de === metInsp.id ? a.para : a.de;
              const seta = a.de === metInsp.id ? "→" : "←";
              const clickM = outro.startsWith("met:") ? `onclick="omSelecionarMetrica('${esc(outro)}')" style="cursor:pointer;border-left:3px solid ${TIPO_COR[a.tipo] || "#64748b"}"` : `style="border-left:3px solid ${TIPO_COR[a.tipo] || "#64748b"}"`;
              return `<span class="chip" ${clickM}>${seta} ${esc(outro.replace(/^met:[^:]+:/, ""))}: ${esc(a.rotulo)}</span>`;
            }).join("")}
          </div>` : ""}
        </div>` : ""}
      </div>

      ${entSel ? `<div class="card" style="margin-bottom:12px;border-left:5px solid ${corPct(entSel.nota_pct)}">
        <div class="row" style="justify-content:space-between;margin-top:0">
          <div>
            <h3 style="margin:0">${entSel.icone} ${esc(entSel.nome)} <code>${esc(entSel.prefixo)}</code>
              <span class="chip" style="color:${corCss(entSel.nota_pct)}">${entSel.nota_pct}% · Nível ${entSel.nivel_int}/5</span>
              <span class="chip">⚖️ Peso Ω: <b>${entSel.peso_global_pct}%</b> (Raio ${entSel.raio}px)</span>
              <span class="chip">Contribui +${entSel.contribuicao_omega_pts} pts em Ω</span>
              <span class="chip">${entSel.metricas_ok}/${entSel.total_metricas} métricas OK</span>
            </h3>
            <div class="muted small" style="margin-top:4px">Pilar: <b>${esc(entSel.pilar_nome)}</b> (${entSel.peso_no_pilar_pct}% do pilar) · Conformidade >=100: <b>${entSel.conforme_100 ? "✓ Sim" : "⚠ Ajustar"}</b></div>
          </div>
          <div class="row" style="margin-top:0">
            ${entSel.tab && entSel.tab !== "omega" ? `<button class="primary small" onclick="go('${esc(entSel.tab)}')">Abrir aba ${esc(entSel.nome)} →</button>` : ""}
          </div>
        </div>
        <div class="row small" style="margin-top:8px">
          <span class="muted"><b>Amarrações diretas (${arestasSel.length}):</b></span>
          ${arestasSel.map((a) => `<span class="chip" style="border-left:3px solid ${TIPO_COR[a.tipo] || "#64748b"}">${esc(a.de)} → ${esc(a.para)}: ${esc(a.rotulo)}</span>`).join("")}
        </div>
        ${renderSubgrafoDimensoes(det)}
        <div class="row" style="margin-top:10px">
          <input placeholder="Filtrar ${entSel.total_metricas} métricas (${esc(entSel.prefixo)}-...)" value="${esc(st.fQ)}" oninput="window._om.fQ=this.value;render(true)" style="min-width:220px;flex:1">
          <select onchange="window._om.fSt=this.value;render(true)">
            ${[["", "Todos os status"], ["bad", "🔴 Falhando"], ["warn", "🟡 Atenção"], ["ok", "🟢 Verdes"]].map(([val, lbl]) => `<option value="${val}" ${st.fSt === val ? "selected" : ""}>${lbl}</option>`).join("")}
          </select>
          ${st.fDim || st.fSt || st.fQ ? `<button class="small" onclick="window._om.fDim='';window._om.fSt='';window._om.fQ='';render(true)">Limpar filtros</button>` : ""}
          <span class="chip">${metsSel.length}/${entSel.total_metricas}</span>
        </div>
        <div class="tbl" style="max-height:42vh;margin-top:8px"><table>
          <tr><th>Código</th><th>Dim</th><th>Métrica</th><th>Valor / Meta</th><th>Peso em Ω</th><th>Ganho se subir</th><th>Status</th><th>Como subir</th></tr>
          ${metsSel.slice(0, 200).map((m) => `<tr>
            <td><code>${esc(m.codigo)}</code></td>
            <td><span class="chip">${esc(m.dimensao)}</span></td>
            <td class="small"><b>${esc(m.nome)}</b><div class="muted small">${esc(m.o_que_e || "")}</div></td>
            <td class="small"><b>${esc(m.valor)}</b><div class="muted small">meta: ${esc(m.meta)}</div></td>
            <td class="small"><code>${Number(m.peso_global_pct || 0).toFixed(4)}%</code></td>
            <td class="small" style="color:${Number(m.ganho_max_omega_pct || 0) > 0 ? "var(--warn)" : "var(--ok)"}">${Number(m.ganho_max_omega_pct || 0) > 0 ? `+${Number(m.ganho_max_omega_pct).toFixed(4)}%` : "0%"}</td>
            <td><span class="chip" style="color:${m.status === "ok" ? "var(--ok)" : m.status === "warn" ? "var(--warn)" : "var(--bad)"}">${esc(m.status)}</span></td>
            <td class="small">${m.status === "ok" ? '<span style="color:var(--ok)">✓ OK</span>' : esc(m.como_subir || "-")}</td>
          </tr>`).join("") || '<tr><td colspan="8" class="muted">Nenhuma métrica neste filtro.</td></tr>'}
        </table></div>
      </div>` : ""}

      ${resSecao(resultados)}

      <div class="grid">
        <div class="card">
          <h3>🚀 Top Alavancas Para Subir Ω Ômega Agora</h3>
          <div class="muted small" style="margin-bottom:6px">Métricas fora da meta ordenadas por impacto ponderado direto em Ω Ômega:</div>
          <div class="tbl" style="max-height:42vh"><table>
            <tr><th>Métrica</th><th>Agente</th><th>Ganho Ω</th><th>Como subir</th></tr>
            ${(data.alavancas_omega || []).slice(0, 15).map((a) => `<tr style="cursor:pointer" onclick="omSelecionar('${esc(a.entidade)}')">
              <td class="small"><code>${esc(a.codigo)}</code><div class="muted">${esc(a.nome)}</div></td>
              <td class="small">${a.entidade_icone} <b>${esc(a.entidade_nome)}</b><div class="muted">peso ${a.peso_entidade_pct}%</div></td>
              <td><b style="color:var(--warn)">+${Number(a.ganho_omega_pct || 0).toFixed(4)}%</b></td>
              <td class="small">${esc(a.como_subir)}</td>
            </tr>`).join("") || '<tr><td colspan="4" class="muted">100% em conformidade máxima!</td></tr>'}
          </table></div>
        </div>
        <div class="card">
          <h3>🏛️ Pilares &amp; Ranking Ponderado (${data.total_entidades} entidades)</h3>
          <div style="display:grid;grid-template-columns:1fr;gap:6px;margin-bottom:10px">
            ${(data.pilares || []).map((p) => `<div onclick="window._om.pilarFiltro=(window._om.pilarFiltro==='${p.id}'?'':'${p.id}');render(true)" style="cursor:pointer;padding:8px;border:1px solid ${st.pilarFiltro === p.id ? "var(--accent)" : "var(--line)"};border-left:4px solid ${esc(p.cor)};border-radius:8px;background:var(--bg)">
              <div class="row" style="justify-content:space-between;margin-top:0"><b>${p.icone} ${esc(p.nome)}</b><span><b>${p.nota_pct}%</b> · peso ${p.peso_global_pct}% (${p.metricas_ok}/${p.total_metricas})</span></div>
            </div>`).join("")}
          </div>
          <div class="tbl" style="max-height:30vh"><table>
            <tr><th>Entidade</th><th>Peso Ω</th><th>Nota</th><th>Métricas</th><th>Raio</th></tr>
            ${(data.ranking || []).map((r) => `<tr style="cursor:pointer;${r.id === st.sel ? "background:rgba(56,189,248,.09)" : ""}" onclick="omSelecionar('${esc(r.id)}')">
              <td class="small">${r.icone} <b>${esc(r.nome)}</b> <code>${esc(r.prefixo)}</code></td>
              <td class="small"><b>${r.peso_global_pct}%</b></td>
              <td class="small"><b style="color:${corCss(r.nota_pct)}">${r.nota_pct}%</b> (Nv.${r.nivel_int})</td>
              <td class="small">${r.metricas_ok}/${r.total_metricas} ${r.conforme_100 ? "✓" : "⚠"}</td>
              <td class="small">${r.raio}px</td>
            </tr>`).join("")}
          </table></div>
        </div>
      </div>`;
  };
})();
