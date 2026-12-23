// Cena do Ômega: Felipe de costas no centro, semideuses perto, guardiões em volta, autônomos e camadas embaixo.
// Nós e ligações: /v1/admin/omega. Estado ao vivo: /v1/ai/status a cada 5 s. Etapa, epíteto e delegações:
// /v1/tartaro/erros a cada 10 s: erro novo faz o responsável estremecer. O canvas #omLuz desenha o que se move.
// /v1/admin/panteao, que é pesado: vem em segundo plano, no máximo a cada 2 min (o mesmo cuidado do palco mitológico).
(function () {
  "use strict";
  let L = 1200, CX = 600, CY = 420;      // a constelação se mede pela janela
  const FILA_MS = 2000, PESADO_MS = 120000, RONDA_MS = 1500;      // na ronda, o estado leve de um guardião por vez
  const PANTEAO = "/v1/admin/panteao", IRIS = "/v1/admin/iris", FILA = "/v1/ai/status", ERROS = "/v1/tartaro/erros?limit=60", SEMI = "/v1/admin/semideuses", LOG = "/v1/audit?limit=40&ocultar_ruido=true", um = (id) => `/v1/panteao/${id}`;
  const CATEGORIA = { cura: "asclepio" };                    // id no Ômega -> categoria na fila, quando muda
  const ORDEM = ["socrates", "arquimedes", "argos", "hermes", "mnemosine", "demeter", "hestia", "cerbero", "prometeu", "atlas", "odisseu", "nemesis", "egide"];

  const cache = (rota) => ((window._gw || {})[rota] || {}).d || null;
  const curto = (n) => String(n.nome || n.id).replace(/\s*\([^)]*\)/, "");
  const cor = (id) => `var(--ag-${id},var(--ouro))`;
  const ha = (t) => (t ? ` · há ${ago(t)}` : "");

  /** Onde cada agente fica. Guardião ou semideus novo entra sozinho no anel dele. */
  function lugares(nos) {
    const lido = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--topo")) || 110, topo = innerWidth < 900 ? Math.max(lido, 180) + 62 : lido, alt = Math.max(780, innerHeight, topo + 690);      // no celular a faixa de cima tem duas linhas
    L = Math.max(1200, document.documentElement.clientWidth); CX = L / 2; const RY2 = (alt - 212 - topo - 78) / 2, RX2 = Math.min(L / 2 - 96, 860), RX = RX2 * 0.69, RY = RY2 * 0.66; CY = topo + 58 + RY2;
    const ags = nos.filter((n) => n.tipo === "agente"), pos = { omega: { x: CX, y: CY, r: 92 } };
    // passos iguais no contorno da elipse, não no ângulo: nas pontas ninguém se amontoa
    const angulos = (rx, ry, n, giro) => { const N = 720, s = [0]; for (let i = 1; i <= N; i++) { const a = (i * 2 * Math.PI) / N; s.push(s[i - 1] + Math.hypot(rx * Math.sin(a), ry * Math.cos(a))); } return Array.from({ length: n }, (_, i) => { const alvo = ((i / n + 0.75 + giro) % 1) * s[N]; return (s.findIndex((x) => x >= alvo) * 2 * Math.PI) / N; }); };
    const anel = (lista, rx, ry, r, giro) => { const as = angulos(rx, ry, lista.length, giro); lista.forEach((n, i) => {
      const a = as[i];
      pos[n.id] = { x: CX + rx * Math.cos(a), y: CY + ry * Math.sin(a), r: r(n) };
    }); };
    const ord = (n) => { const i = ORDEM.indexOf(n.id); return i < 0 ? 99 : i; };
    // o tamanho segue o peso em Ω, como o raio que o endpoint manda
    anel(ags.filter((n) => n.categoria === "guardiao").sort((a, b) => ord(a) - ord(b)), RX, RY, (n) => Math.max(28, Math.min(33, n.raio - 3)), 0);
    // o N2 de cada guardião fica atrás dele, no anel de fora
    const n2 = {}; for (const n of ags) if (n.categoria === "guardiao") { const p = pos[n.id], a = Math.atan2((p.y - CY) / RY, (p.x - CX) / RX); let x = CX + RX2 * Math.cos(a); if (p.y > CY + RY * 0.9) x = p.x + Math.sign(p.x - CX) * 100;      // embaixo, a placa abre para o lado e deixa o nome livre
      n2[n.id] = { x, y: CY + Math.sign(Math.sin(a)) * RY2 * Math.sqrt(Math.max(0, 1 - ((x - CX) / RX2) ** 2)) }; }
    const semis = ags.filter((n) => n.categoria === "semideus"); semis.forEach((n, i) => { pos[n.id] = { x: CX + (i - (semis.length - 1) / 2) * 112, y: alt - 146, r: 27 }; });
    // Íris já está na faixa de cima e Talos é o semideus do Mac mini: cada um aparece uma vez só
    const resto = ags.filter((n) => !["guardiao", "semideus"].includes(n.categoria) && !["iris", "talos"].includes(n.id)), largo = resto.map((n) => 34 + (ags.some((o) => o !== n && curto(o) === curto(n)) ? n.nome : curto(n)).length * 7.6), folga = Math.max(8, Math.min(26, (L - 480 - largo.reduce((a, b) => a + b, 0)) / Math.max(1, resto.length - 1)));
    let xb = CX - (largo.reduce((a, b) => a + b, 0) + folga * (resto.length - 1)) / 2;
    resto.forEach((n, i) => {
      pos[n.id] = { x: xb + largo[i] / 2, y: alt - 30, r: 13, base: true };      xb += largo[i] + folga;      // sem retrato: só o nome talhado na pedra
    });
    return { ags: ags.filter((n) => pos[n.id]), pos, n2, alt, RX, RY, RX2, RY2, topo };
  }

  /** A tarefa da fila é deste agente? Tarefa de guardião roda com app "gateway": não conta como do Quíron. */
  const ehDe = (t, id, categoria) => (categoria === "semideus"
    ? (t.app === id && !ORDEM.includes(t.category)) || (t.category === "semideus" && String(t.title || "").includes(id))
    : t.category === (CATEGORIA[id] || id));
  /** O estado real de um agente: { tipo, texto }. Sem fonte, diz que não há dado. */
  function estadoDe(id, categoria, fila, pan, iris) {
    const meu = (t) => t && ehDe(t, id, categoria);
    if (fila) {
      if (meu(fila.active)) return { tipo: "trabalhando", texto: `na IA há ${Math.round(fila.active.duration_s || 0)}s` };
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
    if (!g) return { tipo: "vazio", texto: categoria === "guardiao" || categoria === "semideus" || id === "iris" ? "sem dados ainda" : "" };
    if (g.pausado) return { tipo: "pausado", texto: "pausado" };
    const etapa = String(g.etapa || ""), quando = ha(g.atualizado_em);
    if (!etapa) return { tipo: "vazio", texto: "sem dados ainda" };
    if (/^(interrogando|cobrando|questionando)/.test(etapa)) return { tipo: "questionando", texto: "questionando" + quando };
    if (/^(ocioso|em_paz)/.test(etapa)) return { tipo: "ocioso", texto: etapa.replace(/_/g, " ") + quando };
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
      const naFileira = p.base && q.base;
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
  /** Anéis gravados em ouro no mármore: as órbitas onde os agentes moram. */
  function astrolabio({ RX, RY, RX2, RY2 }) {
    const el = (rx, ry, w, o, d = "") => `<ellipse cx="${CX}" cy="${CY}" rx="${rx.toFixed(1)}" ry="${ry.toFixed(1)}" fill="none" stroke="#B8862F" stroke-width="${w}" stroke-opacity="${o}"${d ? ` stroke-dasharray="${d}"` : ""}/>`;
    const raios = Array.from({ length: 72 }, (_, i) => { const a = (i * Math.PI) / 36, k = i % 6 ? 1.035 : 1.075, x = Math.cos(a), y = Math.sin(a); return `M${(CX + x * RX * 1.02).toFixed(1)},${(CY + y * RY * 1.02).toFixed(1)}L${(CX + x * RX * k).toFixed(1)},${(CY + y * RY * k).toFixed(1)}`; }).join("");
    return el(RX, RY, 2, 0.7) + el(RX * 1.02, RY * 1.02, 0.8, 0.5) + el(RX2, RY2, 2, 0.7) + el(RX2 * 1.015, RY2 * 1.02, 0.8, 0.5, "2 7") + `<path d="${raios}" stroke="#B8862F" stroke-opacity=".4"/>`;
  }
  window.renderCenaOmega = function (data, st, tipos) {
    const grafo = data.grafo || {};
    if (!(grafo.nos || []).length) return '<p class="muted">Ligações entre agentes: sem dados ainda.</p>';
    const l = L_ATUAL = lugares(grafo.nos), u = (v) => `${v.toFixed(1)}px`;
    const fios = ligacoes(data, l, st, tipos), repetidos = l.ags.map(curto).filter((x, i, t) => t.indexOf(x) !== i);
    const medalhoes = l.ags.map((n) => {
      const p = l.pos[n.id], apagado = st.pilarFiltro && n.pilar !== st.pilarFiltro, rosto = p.base ? "" : `<span class="om-anel">${medalhao(n.id, { icone: curto(n)[0], cor: cor(n.id) })}</span>`;
      return `<button type="button" class="om-ag ${esc(n.categoria)}${p.base ? " base" : ""}${n.id === st.sel ? " sel" : ""}${apagado ? " apagado" : ""}" data-id="${esc(n.id)}" data-cat="${esc(n.categoria)}" onclick="abrirEstela(this.dataset.id,this.dataset.cat,this.querySelector('b').textContent,()=>omSelecionar(this.dataset.id).then(()=>abrirRegistros('#omGrafoCard')))"
        style="left:${u(p.x)};top:${u(p.y - p.r)};--r:${p.r};--cor:${cor(n.id)}" title="${esc(n.nome)}: maturidade ${n.nota_pct}%, peso ${n.peso_global_pct}% em Ω">
        ${rosto}<b>${esc(repetidos.includes(curto(n)) && n.categoria !== "semideus" ? n.nome : curto(n))}</b><i class="om-epiteto"></i><span class="om-estado" data-estado="vazio"></span></button>`;
    }).join("");
    return `<div class="om-cena" id="omCena" style="height:${u(l.alt)};width:${u(L)}">
      <svg viewBox="0 0 ${L} ${l.alt}" aria-hidden="true"><defs><marker id="omSeta" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,1 L10,5 L0,9 z" fill="#7A6A50"/></marker><marker id="omSetaN2" viewBox="0 0 10 10" refX="7" refY="5" markerUnits="userSpaceOnUse" markerWidth="17" markerHeight="17" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#5B21B6"/></marker></defs>
        <g class="om-astro">${astrolabio(l)}</g><g class="om-fios">${fios}</g><g>${fios}</g><g id="omFluxo"></g></svg>
      <canvas id="omLuz" aria-hidden="true"></canvas>
      <div class="om-felipe" style="left:${u(CX)};top:${u(CY)}"><span class="om-foto"><img src="/static/olimpo/conselho/selfie.jpg" alt="Felipe, no centro da constelação"></span><span class="om-placa"><span class="lapidado">Ω ${data.omega_pct}%</span></span></div>
      <span class="om-rotulo" style="left:${u(CX + l.RX * 0.955)};top:${u(CY + l.RY * 0.29)}">N1 interno</span><span class="om-rotulo" style="left:${u(CX + l.RX2 * 0.988)};top:${u(CY + l.RY2 * 0.15)}">N2 externo</span>
      ${Object.entries(l.n2).map(([id, p]) => `<span class="om-n2" data-de="${esc(id)}" style="left:${u(p.x)};top:${u(p.y)};--cor:${cor(id)}" hidden></span>`).join("")}
      <dl class="om-legenda" style="top:${u(l.alt - 288)}"><div><dt class="parceria"></dt><dd>o guardião (N1) e o seu N2</dd></div><div><dt class="aberta"></dt><dd>caso aberto no N2</dd></div><div><dt class="andando"></dt><dd>N2 trabalhando: pulso rápido</dd></div></dl>
      ${medalhoes}</div>`;
  };

  /** Faixa Íris e Gateway: por onde o pedido entra e quem está usando a fila agora. */
  window.renderFaixaOmega = () => (agendar(), `<div class="om-faixa" id="omFaixa">
      <button type="button" onclick="go('iris')"><span><b>Íris</b><span class="small" data-campo="iris">carregando…</span></span></button>
      <span class="om-fio" aria-hidden="true"></span>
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
      const s = (iris || {}).saude, campo = (c, t) => { faixa.querySelector(`[data-campo=${c}]`).textContent = t; };
      campo("iris", s ? `${s.cards_ativos} card(s) ativo(s) · ${estadoDe("iris", "autonomo", fila, pan, iris).texto}` : falhou[IRIS] ? "sem dados ainda" : "carregando…");
      const at = fila && fila.active;
      campo("fila", !fila ? (falhou[FILA] ? "sem dados ainda" : "carregando…") : `${at ? `${at.app} usa ${at.model} há ${Math.round(at.duration_s || 0)}s` : fila.paused ? "fila pausada" : "nenhuma tarefa agora"} · ${fila.waiting} na fila`);
      faixa.classList.toggle("ativa", Boolean(at));
    }
    if (!cena) return;
    cena.querySelectorAll(".om-ag").forEach((b) => {
      const { id, cat } = b.dataset, el = b.querySelector(".om-estado");
      const f = estadoAgora(id, cat);
      b.dataset.estado = f.tipo; el.dataset.estado = f.tipo;
      const curtinho = f.texto.split(" · ")[0]; if (el.textContent !== curtinho) el.textContent = curtinho; b.dataset.texto = f.texto;
      b.querySelector(".om-epiteto").textContent = epitetoDe(id);
    });
    // cada guardião e o N2 dele. Caso aberto: linha cheia, seta e a quantidade; em andamento, o pulso corre
    const g = document.getElementById("omFluxo"); if (!g || !L_ATUAL) return;
    const dele = ((pan || {}).delegacoes || []).filter((d) => d.status === "em_andamento").map((d) => d.origem), vias = [];
    g.innerHTML = ((pan || {}).agentes || []).map((a) => {
      const p = L_ATUAL.pos[a.id], q = L_ATUAL.n2[a.id], placa = cena.querySelector(`.om-n2[data-de="${CSS.escape(a.id)}"]`); if (!p || !q || !placa || !a.n2_nome) return "";
      const leve = cache(um(a.id)) || {}, n = Number((leve.metricas || leve.resumo || {}).n2_pendentes ?? (leve.resumo || {}).delegacoes_pendentes ?? (a.metricas || {}).n2_pendentes ?? 0), anda = dele.includes(a.id);
      placa.hidden = false; placa.classList.toggle("aberta", n > 0); const html = `<b>${esc(a.n2_nome)}</b><small>${n ? `${n} ${n > 1 ? "casos" : "caso"} de ${esc(a.nome)}` : `N2 de ${esc(a.nome)}`}</small>`; if (placa.innerHTML !== html) placa.innerHTML = html;
      const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, sai = dy > 0 ? p.r + 6 + 34 * (dy / d) : p.r + 6, chega = Math.min(d - sai - 12, Math.abs(dx / d) > 0.8 ? 62 : 26);
      const v = [p.x + (dx / d) * sai, p.y + (dy / d) * sai, 0, 0, q.x - (dx / d) * chega, q.y - (dy / d) * chega]; v[2] = (v[0] + v[4]) / 2; v[3] = (v[1] + v[5]) / 2;
      if (n) vias.push({ id: a.id, n, anda, p: v });
      return `<path class="om-parceria${n ? " aberta" : ""}" d="M${v[0].toFixed(1)},${v[1].toFixed(1)} L${v[4].toFixed(1)},${v[5].toFixed(1)}"${n ? ' marker-end="url(#omSetaN2)"' : ""}><title>${esc(a.nome)} passa para ${esc(a.n2_nome)} o que não resolve sozinho${n ? `: ${n} em aberto` : ""}</title></path>`;
    }).join("");
    acender(cena, vias, fila);
  }

  // ---- a luz da cena: tudo aqui vem do que pintar() leu
  const V = { cena: null, canvas: null, vias: [], agentes: [], tarefas: [], quedas: [], p: null };
  const donoDaTarefa = (t) => { const b = V.agentes.find((a) => ehDe(t, a.id, a.cat)); return b ? b.id : null; };
  function acender(cena, vias, fila) {
    const P = window.Palco, cv = document.getElementById("omLuz"); if (!cv || !L_ATUAL) return;
    V.vias = vias; V.agentes = [...cena.querySelectorAll(".om-ag:not(.base)")].filter((b) => L_ATUAL.pos[b.dataset.id]).map((b) => ({ id: b.dataset.id, cat: b.dataset.cat, estado: b.dataset.estado, b, ...L_ATUAL.pos[b.dataset.id] }));
    V.tarefas = ((fila || {}).queue || []).map((t) => ({ dono: donoDaTarefa(t) })); V.espera = Number((fila || {}).waiting || 0);
    for (const a of V.agentes) a.n = V.tarefas.filter((t) => t.dono === a.id).length;
    V.ativo = fila && fila.active ? donoDaTarefa(fila.active) || "?" : null;
    if (V.canvas !== cv) { V.canvas = cv; V.p = P.particulas(180); V.cena = P.cena({ nome: "Ômega", canvas: cv, quadro: luzes }); }
    V.cena.acorda();
  }
  const bez = (p, k) => [(1 - k) * (1 - k) * p[0] + 2 * k * (1 - k) * p[2] + k * k * p[4], (1 - k) * (1 - k) * p[1] + 2 * k * (1 - k) * p[3] + k * k * p[5]];
  /** Cometa: cabeça branca e cauda na cor de quem mandou. */
  function cometa(c, p, k, cor, r = 13) { for (let i = 9; i >= 0; i--) { const f = k - i * 0.022; if (f < 0 || f > 1) continue; const [x, y] = bez(p, f); window.Palco.luz(c, x, y, r * (1 - i * 0.075), cor, 1 - i / 10); } }
  function luzes(c, W, A, dt, t) {
    const P = window.Palco, e = W / L, cor = P.corDe; c.scale(e, e);
    // luz que respira atrás do Felipe e pó de ouro subindo
    P.aura(c, CX, CY, 205 + Math.sin(t * 0.9) * 16, "#f0b94a", 0.62); P.aura(c, CX, CY, 330 + Math.sin(t * 0.6) * 20, "#f7dfa2", 0.55);
    c.strokeStyle = "#c8942f"; c.lineWidth = 2; for (let i = 0; i < 24; i++) { const a = t * 0.06 + (i * Math.PI) / 12, r = 104 + 10 * Math.abs(Math.sin(t * 0.8 + i * 1.7)); c.globalAlpha = 0.55; c.beginPath(); c.moveTo(CX + Math.cos(a) * 99, CY + Math.sin(a) * 99); c.lineTo(CX + Math.cos(a) * r, CY + Math.sin(a) * r); c.stroke(); }
    if (dt && Math.random() < dt * 9) V.p.nasce({ x: CX + (Math.random() - 0.5) * 230, y: CY + 90, vy: -30 - Math.random() * 45, r: 1.4 + Math.random() * 2, dur: 3 + Math.random() * 2, cor: "#e0a32e", onda: 7 });
    // a fila inteira em órbita do centro: uma luz por tarefa, a próxima é a maior
    const n = Math.min(36, V.tarefas.length || V.espera);
    if (n) {
      const R = 134; c.globalAlpha = 0.8; c.strokeStyle = "#b8862f"; c.lineWidth = 1.6; c.setLineDash([4, 7]); c.beginPath(); c.arc(CX, CY, R, 0, 7); c.stroke(); c.setLineDash([]);
      for (let i = n - 1; i >= 0; i--) { const d = (V.tarefas[i] || {}).dono, k = d ? cor(d) : "#c8942f", a = -Math.PI / 2 - (i * Math.PI * 2) / Math.max(n, 6) + t * 0.32, r = i ? 6 : 9; for (let j = 5; j > 0; j--) P.luz(c, CX + Math.cos(a - j * 0.05) * R, CY + Math.sin(a - j * 0.05) * R, r * 1.5 * (1 - j / 7), k, 0.6 * (1 - j / 6)); const x = CX + Math.cos(a) * R, y = CY + Math.sin(a) * R; P.luz(c, x, y, r * 2.3, k, 1); c.globalAlpha = 1; c.fillStyle = k; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.strokeStyle = "#fffdf4"; c.lineWidth = 1.5; c.stroke(); }
    }
    for (const a of V.agentes) {
      window.marcaDoAgente(c, { id: a.id, x: a.x, y: a.y, r: a.r + 2, t, estado: a.estado, n: a.n });
      if (a.id === V.ativo) for (let i = 0; i < 4; i++) { const d = Math.hypot(a.x - CX, a.y - CY) || 1, ux = (a.x - CX) / d, uy = (a.y - CY) / d; cometa(c, [CX + ux * 100, CY + uy * 100, (a.x + CX) / 2 - uy * 40, (a.y + CY) / 2 + ux * 40, a.x - ux * a.r, a.y - uy * a.r], (t * 0.55 + i / 4) % 1, cor(a.id), 12); }      // a IA trabalhando para ele agora
    }
    // caso aberto no N2: o pulso sai do guardião e a ponta da seta diz para onde vai
    for (const v of V.vias) { const k = (t * (v.anda ? 0.75 : 0.3) + v.p[0] * 0.0013) % 1, a = Math.atan2(v.p[5] - v.p[1], v.p[4] - v.p[0]); cometa(c, v.p, k, "#7c3aed", v.anda ? 13 : 9); const [x, y] = bez(v.p, k); c.save(); c.translate(x, y); c.rotate(a); c.globalAlpha = 1; c.fillStyle = "#5b21b6"; c.beginPath(); c.moveTo(9, 0); c.lineTo(-6, -7); c.lineTo(-2, 0); c.lineTo(-6, 7); c.fill(); c.restore(); }
    // erro novo: brasa vermelha do responsável até o Tártaro
    V.quedas = V.quedas.filter((q) => { q.t += dt; const k = q.t / 1.6; if (k >= 1) { for (let i = 0; i < 16; i++) V.p.nasce({ x: q.p[4], y: q.p[5], vx: (Math.random() - 0.5) * 160, vy: -Math.random() * 150, g: 260, r: 2 + Math.random() * 2, dur: 0.9, cor: "#ff5a1c" }); return false; }
      const o = Math.min(1, q.t / 0.7); c.globalAlpha = 1 - o; c.strokeStyle = "#d11f1f"; c.lineWidth = 7 * (1 - o) + 1; c.beginPath(); c.arc(q.a.x, q.a.y, q.a.r + 4 + o * 46, 0, 7); c.stroke(); P.aura(c, q.a.x, q.a.y, q.a.r * 2, "#e02a2a", 1 - k); if (k > 0.2) cometa(c, q.p, (k - 0.2) / 0.8, "#ff3b1c", 16); return true; });
    V.p.desenha(c, dt); c.globalAlpha = 1;
  }

  // ---- log de erros: os mesmos eventos do Tártaro, para quem está no Ômega ou no Olimpo
  let vistos = null, lido = 0;
  function lerLog() {
    const d = cache(ERROS); if (!d || !window.logTartaro || (window._gw[ERROS] || {}).t === lido) return;
    const agora = Date.now() / 1000, evs = window.logTartaro.juntar(window.logTartaro.mudancas(vistos, d.erros || [], agora, lido ? lido / 1000 : agora));
    lido = window._gw[ERROS].t; vistos = window.logTartaro.foto(d.erros || []);
    evs.filter((e) => e.tipo !== "resolveu").forEach((e, i) => setTimeout(() => window.estremecer(e.dono, e.tipo === "nasceu"), i * 350));
  }
  /** O agente responsável treme quando entra erro dele no log: forte no erro novo, leve na repetição. */
  window.estremecer = function (id, forte) {
    if (window.Palco.parado() || document.hidden) return;
    const f = forte ? 1 : 0.45; document.querySelectorAll(`#omCena [data-id="${CSS.escape(id)}"] .om-anel, .conselho-cena [data-id="${CSS.escape(id)}"] .om-anel`).forEach((x) => x.animate([0, -9, 9, -8, 8, -5, 5, -2, 0].map((d) => ({ translate: `${d * f}px ${Math.abs(d) * -0.3 * f}px`, rotate: `${d * f * 0.9}deg` })), { duration: forte ? 950 : 600 }));
    const a = V.agentes.find((x) => x.id === id), z = L_ATUAL && L_ATUAL.pos.tartaro;
    if (a && z && V.canvas && V.canvas.isConnected) V.quedas.push({ a, t: 0, p: [a.x, a.y, a.x + (a.x < CX ? -70 : 70), (a.y + z.y) / 2, z.x, z.y] });
    if (window.conselhoTreme) window.conselhoTreme(id, forte);
  };

  // ---- dados ao vivo: só com o Ômega ou o Olimpo aberto e a aba do navegador à vista
  const falhou = {}, pedido = {}, voando = {}, telas = { omega: pintar };
  const telaAberta = () => telas[location.hash.slice(1).split("?")[0]];
  const pintarTela = () => { const f = telaAberta(); if (f && f !== telas.conversar) lerLog(); if (f) f(window._olimpoVivo = { tarefas: (id, cat) => ((cache(FILA) || {}).queue || []).filter((t) => ehDe(t, id, cat)).length,  estado: estadoAgora, epiteto: epitetoDe, panteao: () => cache(PANTEAO), semideuses: () => (cache(SEMI) || {}).semideuses || [], log: () => (cache(LOG) || {}).events || [], nome: (id) => (window.NOMES_AGENTES || {})[id] || id }); };
  let relogio = null, passo = null;
  function buscar(rota, cada) {
    if (voando[rota] || Date.now() - Math.max(pedido[rota] || 0, ((window._gw || {})[rota] || {}).t || 0) < cada) return;
    voando[rota] = true; pedido[rota] = Date.now();
    api(rota).then(() => { falhou[rota] = false; }, () => { falhou[rota] = true; }).finally(() => { voando[rota] = false; pintarTela(); });
  }
  function tique() {
    if (!telaAberta()) { clearInterval(relogio); clearInterval(passo); relogio = null; return; }
    if (document.hidden) return;
    buscar(FILA, FILA_MS - 200); if (telaAberta() === pintar || telaAberta() === telas.olimpo) buscar(ERROS, 2800); if (telaAberta() === pintar || telaAberta() === telas.panteao) buscar(IRIS, 30000); buscar(PANTEAO, PESADO_MS);
    if (telaAberta() !== pintar) buscar(SEMI, 4800); if (telaAberta() === telas.olimpo || telaAberta() === telas.semideuses) buscar(LOG, FILA_MS - 200);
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
