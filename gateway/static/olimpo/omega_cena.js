// Cena do Ômega: Felipe de costas no centro, semideuses perto, guardiões em volta, autônomos e camadas embaixo.
// Nós e ligações: /v1/admin/omega. A cada 1 s, três leituras leves: fila de IA, delegações ao N2 e erros do log.
// O que mudou entre duas leituras vira ação no quadro seguinte; nada se move por conta própria. O canvas #omLuz desenha.
// Etapa e epíteto: /v1/admin/panteao, que é pesado: vem em segundo plano, no máximo a cada 2 min (o mesmo cuidado do palco mitológico).
(function () {
  "use strict";
  let L = 1200, CX = 600, CY = 420;      // a constelação se mede pela janela
  const FILA_MS = 1000, LACUNA_MS = 10000, PESADO_MS = 120000, RONDA_MS = 1500;      // na ronda, o estado leve de um guardião por vez
  const PANTEAO = "/v1/admin/panteao", IRIS = "/v1/admin/iris", FILA = "/v1/ai/status", ERROS = "/v1/tartaro/erros?limit=60", DELEG = "/v1/atlas/delegacoes?limit=100", SEMI = "/v1/admin/semideuses", LOG = "/v1/audit?limit=40&ocultar_ruido=true", um = (id) => `/v1/panteao/${id}`;
  const CATEGORIA = { cura: "asclepio" };                    // id no Ômega -> categoria na fila, quando muda
  const ORDEM = ["socrates", "arquimedes", "argos", "hermes", "mnemosine", "demeter", "hestia", "cerbero", "prometeu", "atlas", "odisseu", "nemesis", "egide", "jano", "caronte"];

  // o N2 de cada guardião, para o rosto sair antes do servidor; quando ele responde, vale o nome que vier dele
  const N2 = { egide: "Zeus", socrates: "Platão", arquimedes: "Euclides", argos: "Ártemis", hermes: "Apolo", mnemosine: "Clio", demeter: "Perséfone", hestia: "Hefesto", cerbero: "Hades", prometeu: "Métis", atlas: "Têmis", odisseu: "Atena", nemesis: "Dike", jano: "Hécate", caronte: "Érebo" };
  const LUGAR = new Set(["olimpo", "conselho_n2", "oraculo_n3", "tartaro"]), FACE = 24, PORTAL = 42;
  const semAcento = (x) => String(x).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

  const cache = (rota) => ((window._gw || {})[rota] || {}).d || null;
  const curto = (n) => String(n.nome || n.id).replace(/\s*\([^)]*\)/, "");
  const cor = (id) => `var(--ag-${id},var(--bronze))`;
  const ha = (t) => (t ? ` · há ${ago(t)}` : "");

  /** Onde cada agente fica. Guardião ou semideus novo entra sozinho no anel dele. */
  function lugares(nos) {
    const lido = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--topo")) || 110, topo = innerWidth < 900 ? lido + 62 : lido, alt = Math.max(716, innerHeight - 64, topo + 640);      // no celular a faixa de cima tem duas linhas
    L = Math.max(1200, document.documentElement.clientWidth); CX = L / 2; const RY2 = (alt - 196 - topo - 40) / 2, RX2 = Math.min(L / 2 - 96, 860), RX = RX2 * 0.69, RY = RY2 * 0.66; CY = topo + 34 + RY2;
    // só entra quem tem rosto: módulo que o servidor registra sozinho e projeto de teste ficam na lista dos Registros
    const ags = nos.filter((n) => n.tipo === "agente" && window.temRetrato(n.id) || n.id === "iris"), pos = { omega: { x: CX, y: CY, r: 78 } };
    // passos iguais no contorno da elipse, não no ângulo: nas pontas ninguém se amontoa
    const angulos = (rx, ry, n, giro) => { const N = 720, s = [0]; for (let i = 1; i <= N; i++) { const a = (i * 2 * Math.PI) / N; s.push(s[i - 1] + Math.hypot(rx * Math.sin(a), ry * Math.cos(a))); } return Array.from({ length: n }, (_, i) => { const alvo = ((i / n + 0.75 + giro) % 1) * s[N]; return (s.findIndex((x) => x >= alvo) * 2 * Math.PI) / N; }); };
    const anel = (lista, rx, ry, r, giro) => { const as = angulos(rx, ry, lista.length, giro); lista.forEach((n, i) => {
      const a = as[i];
      pos[n.id] = { x: CX + rx * Math.cos(a), y: CY + ry * Math.sin(a), r: r(n) };
    }); };
    const ord = (n) => { const i = ORDEM.indexOf(n.id); return i < 0 ? 99 : i; };
    // medalhão único de 48 px em todas as telas (tokens.css)
    anel(ags.filter((n) => n.categoria === "guardiao").sort((a, b) => ord(a) - ord(b)), RX, RY, () => 24, 0);
    // o N2 de cada guardião fica atrás dele, no anel de fora
    const n2 = {}; for (const n of ags) if (n.categoria === "guardiao") { const p = pos[n.id], a = Math.atan2((p.y - CY) / RY, (p.x - CX) / RX); let x = CX + RX2 * Math.cos(a); if (p.y > CY + RY * 0.9) x = p.x + Math.sign(p.x - CX) * Math.max(72, Math.min(100, RX * 0.2));      // embaixo, a placa abre para o lado e deixa o nome livre
      const y = CY + Math.sign(Math.sin(a)) * RY2 * Math.sqrt(Math.max(0, 1 - ((x - CX) / RX2) ** 2)); n2[n.id] = { x, y, lado: y < CY - RY2 * 0.8 ? (x < CX - 8 ? "esq" : "dir") : "" }; }
    // Íris é a mensageira, entre Felipe e os guardiões; Talos é o semideus do Mac mini: cada um aparece uma vez só
    if (ags.some((n) => n.id === "iris")) pos.iris = { x: CX + 150 + (RX - 150) * 0.33, y: CY + 2, r: 46 };
    // cada um aparece uma vez só: autônomo que também é N2 de alguém (Zeus, da Égide) fica no posto de N2
    for (const [de, p] of Object.entries(n2)) { const id = semAcento(N2[de] || ""); if (ags.some((n) => n.id === id)) pos[id] = { ...p, r: FACE, n2: de }; }
    // lugares são portais, nos cantos: Olimpo e o conselho no alto, o oráculo do outro lado, o Tártaro embaixo
    const legenda = L >= 1360, canto = { olimpo: [24 + PORTAL, topo + 16 + PORTAL], conselho_n2: [40 + PORTAL * 3, topo + 16 + PORTAL], oraculo_n3: [L - (alt < 780 ? 128 : 24) - PORTAL, topo + 54 + PORTAL], tartaro: [L - 24 - PORTAL, alt - 71 - PORTAL] };
    for (const n of ags) if (canto[n.id]) pos[n.id] = { x: canto[n.id][0], y: canto[n.id][1], r: PORTAL };
    // uma fileira só embaixo: semideuses e, depois deles, os autônomos
    const casa = Object.keys(window.NOMES_AGENTES || {}), semis = ags.filter((n) => n.categoria === "semideus").sort((a, b) => casa.indexOf(a.id) - casa.indexOf(b.id)), resto = ags.filter((n) => !["guardiao", "semideus"].includes(n.categoria) && !["iris", "talos"].includes(n.id) && !pos[n.id]);
    const ini = legenda ? 300 : 24, fim = L - 48 - PORTAL * 2, passo = Math.max(72, Math.min(104, (fim - ini - semis.length * 104) / Math.max(1, resto.length)));
    let xb = Math.max(ini, (ini + fim - semis.length * 104 - resto.length * passo) / 2);
    for (const [n, w] of [...semis.map((n) => [n, 104]), ...resto.map((n) => [n, passo])]) { pos[n.id] = { x: xb + w / 2, y: alt - 98, r: FACE, fileira: true }; xb += w; }
    return { ags: ags.filter((n) => pos[n.id]), pos, n2, alt, RX, RY, RX2, RY2, topo, legenda };
  }

  /** A tarefa da fila é deste agente? Tarefa de guardião roda com app "gateway": não conta como do Quíron. */
  const ehDe = (t, id, categoria) => (categoria === "semideus"
    ? (t.app === id && !ORDEM.includes(t.category)) || (t.category === "semideus" && String(t.title || "").includes(id))
    : t.category === (CATEGORIA[id] || id));
  /** O que está na IA agora: a tarefa da vez e as expressas, que rodam fora da fila. */
  const rodando = (fila) => (fila ? [fila.active, ...(fila.expressas || [])].filter((t) => t && t.status !== "queued") : []);
  const segundos = (t) => Math.max(0, Math.floor(Number(t.duration_s || 0) + (Date.now() - (((window._gw || {})[FILA] || {}).t || Date.now())) / 1000));
  /** O estado real de um agente: { tipo, texto }. Sem fonte, diz que não há dado. */
  function estadoDe(id, categoria, fila, pan, iris) {
    const meu = (t) => t && ehDe(t, id, categoria);
    if (fila) {
      const ia = rodando(fila).find(meu); if (ia) return { tipo: "trabalhando", ia, texto: `na IA há ${segundos(ia)}s` };
      const n = (fila.queue || []).filter(meu).length;
      if (n) return { tipo: "fila", texto: n > 1 ? `na fila (${n})` : "na fila" };
    }
    const semi = categoria === "semideus" && ((cache(SEMI) || pan || {}).semideuses || []).find((s) => s.app === id);
    if (semi) {
      const e = Number((semi.saude || {}).erros_ativos || 0);
      return e ? { tipo: "alerta", texto: `${e} erro${e > 1 ? "s" : ""} ativo${e > 1 ? "s" : ""}` } : { tipo: "vigiando", texto: "sem erro ativo" };
    }
    const base = id === "iris" ? iris && { ...iris.estado } : pan && (pan.agentes || []).find((a) => a.id === id), ronda = (window._gw || {})[um(id)], novo = ronda && ronda.d.estado && ronda.t > (((window._gw || {})[PANTEAO] || {}).t || 0);
    const g = novo ? { ...base, atualizado_em: null, ...ronda.d.estado } : base;
    if (!g) return categoria === "guardiao" || categoria === "semideus" || id === "iris" ? { tipo: "vazio", texto: "sem dados ainda" } : { tipo: "", texto: "" };      // sem leitura de estado: nem luz, nem estado inventado
    if (g.pausado) return { tipo: "pausado", texto: "pausado" };
    const etapa = String(g.etapa || ""), quando = ha(g.atualizado_em);
    if (!etapa) return { tipo: "vazio", texto: "sem dados ainda" };
    if (/^(interrogando|cobrando|questionando)/.test(etapa)) return { tipo: "questionando", texto: "questionando" + quando };
    if (/^(ocioso|em_paz)/.test(etapa)) return { tipo: "ocioso", desde: g.atualizado_em, texto: etapa.replace(/_/g, " ") + quando };
    if (/^vigiando/.test(etapa)) return { tipo: "vigiando", texto: etapa.replace(/_/g, " ") + quando };
    if (/erro|derrubado/.test(etapa)) return { tipo: "alerta", texto: etapa.replace(/_/g, " ") + quando };
    return { tipo: "trabalhando", texto: etapa.replace(/_/g, " ") + quando };
  }

  function ligacoes(data, L2, st, tipos) {
    const { pos } = L2, no = Object.fromEntries(data.grafo.nos.map((n) => [n.id, n]));
    const foraDoPilar = (n) => st.pilarFiltro && n && n.id !== "omega" && n.pilar !== st.pilarFiltro;
    return data.grafo.arestas.filter((a) => !a.de.startsWith("pilar:")).map((a) => {
      const compoe = a.tipo === "compoe", para = compoe ? "omega" : a.para, p = pos[a.de], q = pos[para];
      if (!p || !q || foraDoPilar(no[a.de]) || foraDoPilar(no[para])) return "";
      if ((st.modoAresta === "compoe") !== compoe && st.modoAresta !== "todas" && st.modoAresta !== "foco") return "";
      const foco = a.de === st.sel || para === st.sel;
      if (st.modoAresta === "foco" && !foco) return "";
      if (st.modoAresta === "todas" && compoe && !foco) return "";     // o peso de todos de uma vez fica em "Só hierarquia Ω"
      const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, ux = dx / d, uy = dy / d;
      const naFileira = p.fileira && q.fileira;
      const x1 = naFileira ? p.x : p.x + ux * (p.r + 4), y1 = naFileira ? p.y - p.r - 4 : p.y + uy * (p.r + 4);
      const x2 = naFileira ? q.x : q.x - ux * (q.r + 9), y2 = naFileira ? q.y - q.r - 9 : q.y - uy * (q.r + 9);
      // a curva desvia do centro, para não riscar o Felipe
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, vx = mx - CX, vy = my - CY, dc = Math.hypot(vx, vy) || 1, e = compoe ? 0 : Math.max(18, 190 - dc);
      const arco = Math.min(95, 24 + Math.abs(dx) * 0.09);   // na fileira de baixo, passa por cima dos vizinhos
      const qx = naFileira ? mx : mx + (vx / dc) * e, qy = naFileira ? my - arco * 2 : my + (vy / dc) * e;
      const c = tipos.cor[a.tipo] || "#8a7a62", larg = compoe ? Math.max(1.5, (a.forca || 1.5) * 0.9) : Math.max(1.4, Math.min(3.6, (a.forca || 2) * 0.65));
      return `<path class="lig${foco ? " foco" : ""}" data-de="${esc(a.de)}" data-para="${esc(para)}" d="M${x1.toFixed(1)},${y1.toFixed(1)} Q${qx.toFixed(1)},${qy.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" stroke="${c}" stroke-width="${larg.toFixed(1)}"${compoe ? "" : ' marker-end="url(#omSeta)"'}>` +
        `<title>${esc(curto(no[a.de]))} → ${esc(para === "omega" ? "Ômega" : curto(no[para]))}: ${esc(tipos.nome[a.tipo] || a.tipo)}. ${esc(a.rotulo)}</title></path>`;
    }).join("");
  }

  let L_ATUAL = null;
  /** Fração de ciclo de cada agente: nunca dois no mesmo ponto do movimento. */
  const fase = (i) => (i * 0.618034) % 1;
  /** Anéis gravados em ouro no mármore: as órbitas onde os agentes moram. */
  function astrolabio({ RX, RY, RX2, RY2 }) {
    const el = (rx, ry, w, o, d = "") => `<ellipse cx="${CX}" cy="${CY}" rx="${rx.toFixed(1)}" ry="${ry.toFixed(1)}" fill="none" stroke="#B8862F" stroke-width="${w}" stroke-opacity="${o}"${d ? ` stroke-dasharray="${d}"` : ""}/>`;
    const raios = Array.from({ length: 72 }, (_, i) => { const a = (i * Math.PI) / 36, k = i % 6 ? 1.035 : 1.075, x = Math.cos(a), y = Math.sin(a); return `M${(CX + x * RX * 1.02).toFixed(1)},${(CY + y * RY * 1.02).toFixed(1)}L${(CX + x * RX * k).toFixed(1)},${(CY + y * RY * k).toFixed(1)}`; }).join("");
    return el(RX, RY, 2, 0.7) + el(RX * 1.02, RY * 1.02, 0.8, 0.5) + el(RX2, RY2, 2, 0.7) + el(RX2 * 1.015, RY2 * 1.02, 0.8, 0.5, "2 7") + `<path d="${raios}" stroke="#B8862F" stroke-opacity=".4"/>`;
  }
  /** A ponte de Íris: do Felipe até ela, e dela até o anel dos guardiões. */
  function ponte({ pos, RX }) {
    const p = pos.iris; if (!p) return "";
    return `<g class="om-ponte">${window.Iris.ARCO.map((k, i) => { const d = (i - 3) * 3.2; return `<path d="M${CX + 78},${(CY - 4 + d).toFixed(1)}Q${((CX + 78 + p.x) / 2).toFixed(1)},${(CY - 62 + d).toFixed(1)} ${p.x.toFixed(1)},${(p.y - 6 + d).toFixed(1)}T${(CX + RX * 0.995).toFixed(1)},${(CY + 26 + d).toFixed(1)}" stroke="${k}"/>`; }).join("")}</g>`;
  }
  /** A cena antes do grafo: quem mora no Ômega é conhecido; nota, peso e ligação só existem quando o servidor disser. */
  window.omegaSemGrafo = (falhou) => ({ omega_pct: null, falhou, grafo: { arestas: [], nos: [...Object.entries(window.NOMES_AGENTES).map(([id, nome]) => ({ id, nome, categoria: window.SEMIDEUSES_IDS.has(id) ? "semideus" : "guardiao" })), { id: "iris", nome: "Íris", categoria: "autonomo" }, { id: "tartaro", nome: "Tártaro", categoria: "tartaro" }].map((n) => ({ tipo: "agente", ...n })) } });
  /** O posto de N2: rosto, anel roxo com o selo N2 e, embaixo, de quem ele é ou quantos casos tem na mão. */
  const postoN2 = (de, nome, n) => `<span class="om-anel">${medalhao(semAcento(nome), { cor: cor(de) })}<em>N2</em></span><span class="om-dizer"><b>${esc(nome)}</b><small>${n ? `${n} ${n > 1 ? "casos" : "caso"} de ` : "N2 de "}${esc((window.NOMES_AGENTES || {})[de] || de)}</small></span><i class="om-epiteto"></i><span class="om-estado"></span>`;
  window.renderCenaOmega = function (data, st, tipos) {
    const grafo = data.grafo || {};
    if (!(grafo.nos || []).length) return '<p class="muted">Ligações entre agentes: sem dados ainda.</p>';
    const l = L_ATUAL = lugares(grafo.nos), u = (v) => `${v.toFixed(1)}px`;
    const fios = ligacoes(data, l, st, tipos), repetidos = l.ags.map(curto).filter((x, i, t) => t.indexOf(x) !== i);
    const nota = (n) => (n.nota_pct == null ? "" : ` data-nota="nota ${esc(String(n.nota_pct).replace(".", ","))}%"`);
    const medalhoes = l.ags.map((n, i) => {
      if (l.pos[n.id].n2) return "";
      const p = l.pos[n.id], apagado = st.pilarFiltro && n.pilar !== st.pilarFiltro, rosto = n.id === "iris" ? `<span class="om-anel">${window.Iris.figura()}</span>` : `<span class="om-anel">${medalhao(n.id, { cor: cor(n.id) })}</span>`;
      return `<button type="button" class="om-ag ${esc(n.categoria)}${LUGAR.has(n.id) ? " portal" : ""}${n.id === st.sel ? " sel" : ""}${apagado ? " apagado" : ""}" data-id="${esc(n.id)}" data-cat="${esc(n.categoria)}"${nota(n)} onclick="abrirEstela(this.dataset.id,this.dataset.cat,this.querySelector('b').textContent,()=>omSelecionar(this.dataset.id).then(()=>abrirRegistros('#omGrafoCard')))"
        style="left:${u(p.x)};top:${u(p.y - p.r)};--r:${p.r};--cor:${cor(n.id)};--fase:${(-7 * fase(i)).toFixed(2)}s;--lado:${Math.abs(p.x - CX) < 8 ? 0 : Math.sign(CX - p.x)}" title="${esc(n.nome)}${n.nota_pct == null ? "" : `: maturidade ${n.nota_pct}%, peso ${n.peso_global_pct}% em Ω`}">
        ${rosto}<b>${esc(repetidos.includes(curto(n)) && n.categoria !== "semideus" ? n.nome.replace(/[()]/g, "") : curto(n))}</b><i class="om-epiteto"></i><span class="om-estado" data-estado="vazio"></span></button>`;
    }).join("");
    return `<div class="om-cena" id="omCena" style="height:${u(l.alt)};width:${u(L)}">
      <svg viewBox="0 0 ${L} ${l.alt}" aria-hidden="true"><defs><marker id="omSeta" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,1 L10,5 L0,9 z" fill="#7A6A50"/></marker><marker id="omSetaN2" viewBox="0 0 10 10" refX="7" refY="5" markerUnits="userSpaceOnUse" markerWidth="17" markerHeight="17" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#5B21B6"/></marker></defs>
        <g class="om-astro">${astrolabio(l)}</g>${ponte(l)}<g class="om-fios">${fios}</g><g>${fios}</g><g id="omFluxo"></g></svg>
      <canvas id="omLuz" aria-hidden="true"></canvas>
      <div class="om-felipe" style="left:${u(CX)};top:${u(CY)}"><span class="om-foto"><img src="/static/olimpo/conselho/selfie.jpg" alt="Felipe, no centro da constelação"></span><span class="om-placa"><span class="lapidado">Ω ${data.omega_pct == null ? (data.falhou ? '<small>sem dados ainda</small>' : '<span class="om-espera"></span>') : `${data.omega_pct}%`}</span></span></div>
      <span class="om-rotulo" style="left:${u(CX + l.RX * 0.955)};top:${u(CY + l.RY * 0.29)}">N1 interno</span><span class="om-rotulo" style="left:${u(CX + l.RX2 * 0.988)};top:${u(CY + l.RY2 * 0.15)}">N2 externo</span>
      ${Object.entries(l.n2).map(([de, p]) => { const id = semAcento(N2[de] || ""), eu = l.pos[id] && l.pos[id].n2 === de && l.ags.find((n) => n.id === id);
        return `<button type="button" class="om-n2${p.lado ? ` ${p.lado}` : ""}" data-de="${esc(de)}"${eu ? ` data-id="${id}" data-cat="${esc(eu.categoria)}"` : ""} style="left:${u(p.x)};top:${u(p.y)};--r:${FACE};--cor:${cor(de)}"${N2[de] ? "" : " hidden"}>${postoN2(de, N2[de] || "", null)}</button>`; }).join("")}
      ${l.legenda ? `<dl class="om-legenda" style="top:${u(l.alt - 176)}"><div><dt class="feixe"></dt><dd>feixe até o centro: usando a IA agora</dd></div><div><dt class="aberta"></dt><dd>pulso na seta: passou o caso ao N2</dd></div><div><dt class="cone"></dt><dd>cone girando: vigiando; sem cor: ocioso</dd></div><div><dt class="orbita"></dt><dd>luz em órbita: tarefa esperando na fila</dd></div><div><dt class="brasa"></dt><dd>tremor e brasa: erro novo no Tártaro</dd></div></dl>` : ""}
      ${medalhoes}</div>`;
  };

  /** Faixa do Gateway: quem está usando a fila agora. */
  window.renderFaixaOmega = () => (agendar(), `<div class="om-faixa" id="omFaixa">
      <button type="button" onclick="omConstelacao()"><span><b>✨ Constelação</b><span class="small">céu de métricas do Ω</span></span></button>
      <button type="button" onclick="go('ai')"><span><b>Fila de IA</b><span class="small" data-campo="fila">carregando…</span></span></button></div>`);

  /** Estado com o que já chegou: a fila responde antes do Panteão; até ele vir, o resto está "carregando…". */
  function estadoAgora(id, cat) {
    const pan = cache(PANTEAO), e = estadoDe(id, cat, cache(FILA), pan, cache(IRIS));
    return e.tipo === "vazio" && !pan && !falhou[PANTEAO] && (cat === "guardiao" || cat === "semideus") ? { tipo: "vazio", texto: "carregando…" } : e;
  }
  function epitetoDe(id) {
    const pan = cache(PANTEAO) || {}, a = (pan.agentes || []).find((x) => x.id === id) || (pan.semideuses || []).find((x) => x.app === id);
    return (a && a.epiteto) || "";
  }

  function pintar() {
    const cena = document.getElementById("omCena"), faixa = document.getElementById("omFaixa");
    const fila = cache(FILA), pan = cache(PANTEAO), iris = cache(IRIS);
    if (faixa) {
      const campo = (c, t) => { faixa.querySelector(`[data-campo=${c}]`).textContent = t; };
      const at = rodando(fila)[0];
      campo("fila", !fila ? (falhou[FILA] ? "sem dados ainda" : "carregando…") : `${at ? `${at.app} usa ${at.model} há ${segundos(at)}s` : fila.paused ? "fila pausada" : "nenhuma tarefa agora"} · ${fila.waiting} na fila`);
      faixa.classList.toggle("ativa", Boolean(at));
    }
    if (!cena) return;
    cena.querySelectorAll(".om-ag,.om-n2[data-id]").forEach((b) => {
      const { id, cat } = b.dataset, el = b.querySelector(".om-estado");
      const f = estadoAgora(id, cat);
      if (f.tipo === "alerta" && !["alerta", "vazio", undefined].includes(b.dataset.estado)) window.estremecer(id);
      b.dataset.estado = f.tipo; el.dataset.estado = f.tipo; b.dataset.ia = f.ia ? "1" : "";
      if (f.tipo !== "ocioso") delete V.ocio[id]; else V.ocio[id] = Math.min(V.ocio[id] || Date.now() / 1000, f.desde || Infinity);
      const curtinho = f.texto.split(" · ")[0] || b.dataset.nota || ""; if (el.textContent !== curtinho) el.textContent = curtinho; b.dataset.texto = f.texto;
      b.querySelector(".om-epiteto").textContent = epitetoDe(id);
      if (id === "iris" && iris && iris.saude) { const n = Number(iris.saude.cards_ativos) || 0; if (V.cards != null && n > V.cards && !window.Palco.parado()) V.voos.push({ t: 0 }); V.cards = n; el.textContent = `${n} card${n === 1 ? "" : "s"}, ${f.texto.split(" · ")[0]}`; }      // card novo: Felipe pediu, Íris leva
    });
    // cada guardião e o N2 dele. Caso aberto: linha cheia, seta e a quantidade; em andamento, o pulso corre
    const g = document.getElementById("omFluxo"); if (!g || !L_ATUAL) return;
    const abertas = ((cache(DELEG) || pan || {}).delegacoes || []).filter((d) => d.status === "em_andamento" || d.status === "pendente"), certo = cache(DELEG) && abertas.length < 100; V.rotas = {};      // lista inteira: a conta é dela
    g.innerHTML = ((pan || {}).agentes || []).map((a) => {
      const p = L_ATUAL.pos[a.id], q = L_ATUAL.n2[a.id], placa = cena.querySelector(`.om-n2[data-de="${CSS.escape(a.id)}"]`); if (!p || !q || !placa || !a.n2_nome) return "";
      const leve = cache(um(a.id)) || {}, minhas = abertas.filter((d) => d.origem === a.id), anda = minhas.some((d) => d.status === "em_andamento"), n = certo ? minhas.length : Number((leve.metricas || leve.resumo || {}).n2_pendentes ?? (leve.resumo || {}).delegacoes_pendentes ?? (a.metricas || {}).n2_pendentes ?? 0);
      placa.hidden = false; placa.classList.toggle("aberta", n > 0); placa.classList.toggle("andando", anda); if (placa._dito !== a.n2_nome + n) { placa._dito = a.n2_nome + n; const d = placa.querySelector(".om-dizer"), novo = document.createElement("div"); novo.innerHTML = postoN2(a.id, a.n2_nome, n); d.innerHTML = novo.querySelector(".om-dizer").innerHTML; const m = placa.querySelector(".medalhao"), m2 = novo.querySelector(".medalhao"); if (m.innerHTML !== m2.innerHTML) m.replaceWith(m2); }
      q.anda = anda; q.casos = n; placa.onclick = () => (placa.dataset.id ? window.abrirEstela(placa.dataset.id, placa.dataset.cat, a.n2_nome) : window.abrirEstela(a.id, "guardiao", a.nome)); placa.title = placa.dataset.id ? a.n2_nome : `${a.n2_nome}, N2 de ${a.nome}: abre ${a.nome}`;
      const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, sai = dy > 0 ? p.r + 6 + 34 * (dy / d) : p.r + 6, chega = Math.min(d - sai - 12, FACE + 12);
      const v = [p.x + (dx / d) * sai, p.y + (dy / d) * sai, 0, 0, q.x - (dx / d) * chega, q.y - (dy / d) * chega]; v[2] = (v[0] + v[4]) / 2; v[3] = (v[1] + v[5]) / 2;
      V.rotas[a.id] = { p: v, placa };
      return `<path class="om-parceria${n ? " aberta" : ""}" d="M${v[0].toFixed(1)},${v[1].toFixed(1)} L${v[4].toFixed(1)},${v[5].toFixed(1)}"${n ? ' marker-end="url(#omSetaN2)"' : ""}><title>${esc(a.nome)} passa para ${esc(a.n2_nome)} o que não resolve sozinho${n ? `: ${n} em aberto` : ""}</title></path>`;
    }).join("");
    lerDelegacoes(); acender(cena, fila);
  }

  // ---- a luz da cena: tudo aqui vem do que pintar() leu, e o tempo anda pelo delta de cada quadro
  const V = { cena: null, canvas: null, t: 0, agentes: [], ia: [], luzes: new Map(), rotas: {}, passes: [], quedas: [], voos: [], cards: null, ocio: {}, p: null, del: null, delT: 0 };
  const donoDaTarefa = (t) => { const b = V.agentes.find((a) => ehDe(t, a.id, a.cat)); return b || null; };
  const TAU = Math.PI * 2, ORBITA = [122, 134, 146], PASSE_S = 0.8;
  function acender(cena, fila) {
    const P = window.Palco, cv = document.getElementById("omLuz"); if (!cv || !L_ATUAL) return;
    V.agentes = [...cena.querySelectorAll(".om-ag,.om-n2[data-id]")].map((b, i) => ({ id: b.dataset.id, cat: b.dataset.cat, estado: b.dataset.estado, fase: fase(i), b, ...L_ATUAL.pos[b.dataset.id] })).filter((a) => a.r);
    V.ia = rodando(fila).map((t) => ({ t, a: donoDaTarefa(t) })).filter((x) => x.a);
    // cada tarefa esperando é uma luz: quem chega sai do dono e entra na órbita; quem é atendido sai dela
    const fila36 = ((fila || {}).queue || []).slice(0, 36), ids = new Set(fila36.map((t) => t.task_id)), primeira = V.canvas !== cv && !V.luzes.size;
    for (const id of V.luzes.keys()) if (!ids.has(id)) V.luzes.delete(id);
    for (const t of fila36) { const l = V.luzes.get(t.task_id) || { ang: fase(V.nasceu = (V.nasceu || 0) + 1) * TAU, k: primeira ? 1 : 0 }; l.dono = donoDaTarefa(t); l.desde = Number(t.created_at) || Date.now() / 1000; V.luzes.set(t.task_id, l); }
    if (V.canvas !== cv) { V.canvas = cv; V.passes = []; V.quedas = []; V.p = P.particulas(180); V.cena = P.cena({ nome: "Ômega", canvas: cv, quadro: luzes }); }
    V.cena.acorda();
  }
  /** Delegação nova, ou que o N2 começou a tratar, entre duas leituras: vira um pulso. A primeira leitura não é novidade. */
  function lerDelegacoes() {
    const g = (window._gw || {})[DELEG]; if (!g || g.t === V.delT) return;
    const l = g.d.delegacoes || [], antes = V.del && g.t - V.delT < LACUNA_MS ? V.del : null; V.delT = g.t; V.del = new Map(l.map((d) => [d.delegacao_id, d.status]));
    if (!antes || window.Palco.parado()) return;
    l.filter((d) => (d.status === "pendente" || d.status === "em_andamento") && antes.get(d.delegacao_id) !== d.status && g.t / 1000 - Number(d.atualizado_em || 0) < 60 && V.rotas[d.origem]).slice(0, 6)
      .forEach((d, i) => V.passes.push({ de: d.origem, titulo: d.titulo || d.acao_pedida || "", t: -0.5 * i }));
  }
  const bez = (p, k) => [(1 - k) * (1 - k) * p[0] + 2 * k * (1 - k) * p[2] + k * k * p[4], (1 - k) * (1 - k) * p[1] + 2 * k * (1 - k) * p[3] + k * k * p[5]];
  /** Cometa: cabeça branca e cauda na cor de quem mandou. */
  function cometa(c, p, k, cor, r = 13, passo = 0.022) { for (let i = 9; i >= 0; i--) { const f = k - i * passo; if (f < 0 || f > 1) continue; const [x, y] = bez(p, f); window.Palco.luz(c, x, y, r * (1 - i * 0.075), cor, 1 - i / 10); } }
  const roda = (c, x, y, r, a, b, cor, l, al) => { c.globalAlpha = al; c.strokeStyle = cor; c.lineWidth = l; c.beginPath(); c.arc(x, y, r, a, b); c.stroke(); };

  /** Usando a IA: feixe do agente até o centro, com luzes correndo a 120 px/s. */
  function feixe(c, a, cor) {
    const d = Math.hypot(CX - a.x, CY - a.y) || 1, ux = (CX - a.x) / d, uy = (CY - a.y) / d, ini = a.r + 4, fim = d - 84; if (fim <= ini) return;
    window.feixeDeLuz(c, a.x + ux * ini, a.y + uy * ini, a.x + ux * fim, a.y + uy * fim, cor, V.t, a.fase);
  }
  function luzes(c, W, A, dt) {
    const P = window.Palco, e = W / L, cor = P.corDe, t = (V.t += dt); c.scale(e, e);
    // luz que respira atrás do Felipe e pó de ouro subindo
    P.aura(c, CX, CY, 205 + Math.sin(t * 0.9) * 16, "#f0b94a", 0.62); P.aura(c, CX, CY, 330 + Math.sin(t * 0.6) * 20, "#f7dfa2", 0.55);
    if (dt && Math.random() < dt * 9) V.p.nasce({ x: CX + (Math.random() - 0.5) * 230, y: CY + 90, vy: -30 - Math.random() * 45, r: 1.4 + Math.random() * 2, dur: 3 + Math.random() * 2, cor: "#e0a32e", onda: 7 });
    for (const a of V.agentes) window.sinalDoEstado(c, { ...a, t: V.t, desde: V.ocio[a.id] });
    // o N2 com caso na mão acende: esperando, uma luz por caso; em andamento, aura e anel girando
    for (const [de, q] of Object.entries(L_ATUAL.n2)) if (q.casos) window.sinalDoEstado(c, { id: de, estado: q.anda ? "trabalhando" : "fila", x: q.x, y: q.y, r: FACE + 3, t: V.t, n: q.anda ? 0 : q.casos });
    for (const { t: tarefa, a } of V.ia) { feixe(c, a, cor(a.id)); { const el = a.b.querySelector(".om-estado"), s = `na IA há ${segundos(tarefa)}s`; if (a.b.dataset.ia && el.textContent !== s) el.textContent = s; } }
    // a fila: uma luz por tarefa em volta do centro; quanto mais espera, mais rápido gira
    if (V.luzes.size) for (const R of ORBITA.slice(0, V.luzes.size)) { c.setLineDash([4, 7]); roda(c, CX, CY, R, 0, TAU, "#b8862f", 1.2, 0.6); c.setLineDash([]); }
    let i = 0; for (const l of V.luzes.values()) {
      const R = ORBITA[i++ % 3], w = Math.min(1.8, 0.12 + 0.004 * Math.max(0, Date.now() / 1000 - l.desde)), k = l.dono ? cor(l.dono.id) : "#c8942f"; l.ang += w * dt; l.k = Math.min(1, l.k + dt / 0.8);
      const f = l.k * l.k * (3 - 2 * l.k), de = l.k < 1 && l.dono, px = CX + Math.cos(l.ang) * R, py = CY + Math.sin(l.ang) * R, x = de ? de.x + (px - de.x) * f : px, y = de ? de.y + (py - de.y) * f : py;
      if (!de) for (let j = 8; j > 0; j--) { const b = l.ang - j * (0.03 + 0.05 * w); P.luz(c, CX + Math.cos(b) * R, CY + Math.sin(b) * R, 9 * (1 - j / 10), k, 0.6 * (1 - j / 9)); }
      P.luz(c, x, y, 16, k, 1); c.globalAlpha = 1; c.fillStyle = k; c.beginPath(); c.arc(x, y, 6, 0, TAU); c.fill(); c.strokeStyle = "#fffdf4"; c.lineWidth = 1.5; c.stroke();
    }
    // delegação: o pulso sai do N1, chega ao N2 em 800 ms e o N2 acende; o rótulo vai junto e fica para ser lido
    V.passes = V.passes.filter((q) => {
      q.t += dt; if (q.t < 0) return true; const via = V.rotas[q.de]; if (!via) { if (q.no) q.no.remove(); return false; }
      const f = Math.min(1, q.t / PASSE_S), [x, y] = bez(via.p, f), a = Math.atan2(via.p[5] - via.p[1], via.p[4] - via.p[0]), k = cor(q.de);
      if (!q.no && V.canvas) { q.no = document.createElement("span"); q.no.className = "om-recado"; q.no.style.setProperty("--cor", `var(--ag-${q.de},var(--bronze))`); q.no.textContent = q.titulo; V.canvas.parentElement.append(q.no); }
      if (q.no) { const pl = via.placa, fx = pl.offsetLeft, fy = pl.offsetTop + pl.offsetHeight - FACE + 4; q.no.style.transform = `translate(${(x + (fx - x) * f).toFixed(1)}px,${(y + 16 + (fy - y - 16) * f).toFixed(1)}px) translateX(-50%)`; }      // termina logo abaixo da placa do N2, sem tapar rosto
      if (f < 1) { roda(c, via.p[0], via.p[1], 8 + 26 * f, 0, TAU, k, 3, 1 - f); cometa(c, via.p, f, k, 22, 0.05); c.save(); c.translate(x, y); c.rotate(a); c.globalAlpha = 1; c.fillStyle = "#5b21b6"; c.strokeStyle = "#fff"; c.lineWidth = 2; c.beginPath(); c.moveTo(15, 0); c.lineTo(-9, -11); c.lineTo(-3, 0); c.lineTo(-9, 11); c.closePath(); c.stroke(); c.fill(); c.restore(); }
      else if (!q.chegou) { q.chegou = 1; via.placa.querySelector(".medalhao").animate([{ boxShadow: "0 0 0 0 rgba(255,217,138,1),0 0 0 0 rgba(124,58,237,0)", filter: "brightness(1.9)", scale: "1.16" }, { boxShadow: "0 0 0 16px rgba(255,217,138,0),0 0 40px 12px rgba(124,58,237,.9)", filter: "brightness(1.25)", scale: "1.06", offset: 0.35 }, { boxShadow: "0 0 0 0 rgba(255,217,138,0),0 0 0 0 rgba(124,58,237,0)", filter: "none", scale: "1" }], { duration: 1600, easing: "ease-out" }); for (let n = 0; n < 14; n++) V.p.nasce({ x, y, vx: (Math.random() - 0.5) * 190, vy: (Math.random() - 0.5) * 190, r: 2.4, dur: 0.7, cor: k }); }
      if (q.t < 4) return true; q.no.remove(); return false;
    });
    V.voos = V.voos.filter((q) => { const p = L_ATUAL.pos.iris; q.t += dt; if (p) cometa(c, [CX + 78, CY - 4, (CX + 78 + p.x) / 2, CY - 62, p.x, p.y], q.t / 0.9, "#8a5cc9", 20, 0.05); return q.t < 1.2; });
    // erro novo: o anel vermelho pulsa duas vezes e a brasa vai do responsável até o Tártaro
    V.quedas = V.quedas.filter((q) => { q.t += dt; const k = q.t / 1.6; if (k >= 1) { for (let n = 0; n < 16; n++) V.p.nasce({ x: q.p[4], y: q.p[5], vx: (Math.random() - 0.5) * 160, vy: -Math.random() * 150, g: 260, r: 2 + Math.random() * 2, dur: 0.9, cor: "#ff5a1c" }); return false; }
      const o = (q.t / 0.5) % 1; if (q.t < 1) { roda(c, q.a.x, q.a.y, q.a.r + 5 + o * 26, 0, TAU, "#d11f1f", 7 * (1 - o) + 1, 1 - o); P.aura(c, q.a.x, q.a.y, q.a.r * 2.1, "#e02a2a", 1 - o); } if (q.t > 0.3) cometa(c, q.p, (q.t - 0.3) / 1.3, "#ff3b1c", 17); return true; });
    V.p.desenha(c, dt); c.globalAlpha = 1;
  }

  // ---- log de erros: os mesmos eventos do Tártaro, para quem está no Ômega ou no Olimpo
  let vistos = null, lido = 0;
  function lerLog() {
    const d = cache(ERROS); if (!d || !window.logTartaro || (window._gw[ERROS] || {}).t === lido) return;
    if (window._gw[ERROS].t - lido > LACUNA_MS) vistos = null;      // voltou de outra tela: o que passou não é de agora
    const agora = Date.now() / 1000, evs = window.logTartaro.juntar(window.logTartaro.mudancas(vistos, d.erros || [], agora, lido ? lido / 1000 : agora));
    lido = window._gw[ERROS].t; vistos = window.logTartaro.foto(d.erros || []);
    evs.filter((e) => e.tipo !== "resolveu").forEach((e, i) => setTimeout(() => window.estremecer(e.dono, e.tipo === "nasceu"), i * 350));
  }
  /** O agente responsável treme quando entra erro dele no log: 3 px por 300 ms. */
  const tremeu = {};
  window.estremecer = function (id, forte) {
    if (window.Palco.parado() || document.hidden || Date.now() - (tremeu[id] || 0) < 1200) return; tremeu[id] = Date.now();
    document.querySelectorAll(`#omCena [data-id="${CSS.escape(id)}"] .om-anel, .conselho-cena [data-id="${CSS.escape(id)}"] .om-anel`).forEach((x) => x.animate([0, -3, 3, -3, 3, -3, 3, 0].map((d) => ({ translate: `${d}px 0` })), { duration: 300 }));
    const a = V.agentes.find((x) => x.id === id), z = L_ATUAL && L_ATUAL.pos.tartaro;
    if (a && z && V.canvas && V.canvas.isConnected) V.quedas.push({ a, t: 0, p: [a.x, a.y, a.x + (a.x < CX ? -70 : 70), (a.y + z.y) / 2, z.x, z.y] });
    if (window.conselhoTreme) window.conselhoTreme(id, forte);
  };

  // ---- dados ao vivo: só com o Ômega ou o Olimpo aberto e a aba do navegador à vista
  const falhou = {}, pedido = {}, voando = {}, telas = { omega: pintar };
  const telaAberta = () => telas[location.hash.slice(1).split("?")[0]];
  const pintarTela = () => { const f = telaAberta(); if (f && f !== telas.conversar) lerLog(); if (f) f(window._olimpoVivo = { tarefas: (id, cat) => ((cache(FILA) || {}).queue || []).filter((t) => ehDe(t, id, cat)).length,  estado: estadoAgora, epiteto: epitetoDe, panteao: () => cache(PANTEAO), fila: () => cache(FILA), semideuses: () => (cache(SEMI) || {}).semideuses || [], log: () => (cache(LOG) || {}).events || [], nome: (id) => (window.NOMES_AGENTES || {})[id] || id }); };
  let relogio = null, passo = null;
  function buscar(rota, cada) {
    if (voando[rota] || Date.now() - Math.max(pedido[rota] || 0, ((window._gw || {})[rota] || {}).t || 0) < cada) return;
    voando[rota] = true; pedido[rota] = Date.now();
    api(rota, { cache: "no-store" }).then(() => { falhou[rota] = false; }, () => { falhou[rota] = true; }).finally(() => { voando[rota] = false; pintarTela(); });
  }
  function tique() {
    if (!telaAberta()) { clearInterval(relogio); clearInterval(passo); relogio = null; return; }
    if (document.hidden) return;
    buscar(FILA, FILA_MS - 200); if (telaAberta() === pintar) { buscar(DELEG, FILA_MS - 200); buscar(ERROS, FILA_MS - 200); } else if (telaAberta() === telas.olimpo) buscar(ERROS, 2800); if (telaAberta() === pintar || telaAberta() === telas.panteao || telaAberta() === telas.conversar) buscar(IRIS, 30000); buscar(PANTEAO, PESADO_MS);
    if (telaAberta() !== pintar) buscar(SEMI, 4800); if (telaAberta() === telas.olimpo || telaAberta() === telas.semideuses || telaAberta() === telas.conversar) buscar(LOG, 1800);
  }
  /** Um guardião por vez, do mais desatualizado: a volta inteira leva uns 20 s sem pesar no servidor. A primeira é mais rápida. */
  let rondando = false, proxima = 0;
  function rondar() {
    if (rondando || document.hidden || !telaAberta() || telaAberta() === telas.semideuses || Date.now() < proxima) return;
    const t = (id) => pedido[um(id)] || 0, id = ORDEM.reduce((a, b) => (t(b) < t(a) ? b : a)), primeira = !t(id), ini = Date.now(); rondando = true; pedido[um(id)] = ini;
    api(um(id)).catch(() => {}).finally(() => { rondando = false; proxima = Date.now() + Math.max(primeira ? 200 : RONDA_MS, 4 * (Date.now() - ini)); pintarTela(); });
  }
  function agendar() {
    setTimeout(() => { pintarTela(); tique(); }, 0);
    if (!relogio) { relogio = setInterval(tique, FILA_MS); clearInterval(passo); passo = setInterval(rondar, 200); }
  }
  document.addEventListener("pointerover", (ev) => {
    const cena = document.getElementById("omCena");
    if (!cena || !cena.contains(ev.target)) return;
    const b = ev.target.closest(".om-ag"), id = b && b.dataset.id;
    cena.classList.toggle("com-foco", Boolean(id));
    cena.querySelectorAll(".lig").forEach((p) => p.classList.toggle("perto", Boolean(id) && (p.dataset.de === id || p.dataset.para === id)));
  });
  let janela = 0;
  addEventListener("resize", () => { clearTimeout(janela); janela = setTimeout(() => { if (telaAberta() === pintar && document.getElementById("omCena")) render(true); }, 250); });
  window.olimpoAoVivo = (aba, pintarAba) => { telas[aba] = pintarAba; agendar(); };
})();
