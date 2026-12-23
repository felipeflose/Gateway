// Cena do Ômega: Felipe de costas no centro, semideuses perto, guardiões em volta, autônomos e camadas embaixo.
// Nós e ligações: /v1/admin/omega. Estado ao vivo: /v1/ai/status a cada 5 s. Etapa, epíteto e delegações:
// /v1/admin/panteao, que é pesado: vem em segundo plano, no máximo a cada 2 min (o mesmo cuidado do palco mitológico).
(function () {
  "use strict";
  const L = 1200, CX = 600, CY = 420, FILA_MS = 5000, PESADO_MS = 120000;
  const PANTEAO = "/v1/admin/panteao", IRIS = "/v1/admin/iris", FILA = "/v1/ai/status";
  const CATEGORIA = { cura: "asclepio" };                    // id no Ômega -> categoria na fila, quando muda
  const ORDEM = ["socrates", "arquimedes", "argos", "hermes", "mnemosine", "demeter", "hestia", "cerbero", "prometeu", "atlas", "odisseu", "nemesis", "egide"];

  const cache = (rota) => ((window._gw || {})[rota] || {}).d || null;
  const curto = (n) => String(n.nome || n.id).replace(/\s*\([^)]*\)/, "");
  const cor = (id) => `var(--ag-${id},var(--ouro))`;
  const ha = (t) => (t ? ` · há ${ago(t)}` : "");

  /** Onde cada agente fica. Guardião ou semideus novo entra sozinho no anel dele. */
  function lugares(nos) {
    const ags = nos.filter((n) => n.tipo === "agente"), pos = { omega: { x: CX, y: CY, r: 92 } };
    const anel = (lista, rx, ry, r, giro) => lista.forEach((n, i) => {
      const a = -Math.PI / 2 + giro + (i * 2 * Math.PI) / lista.length;
      pos[n.id] = { x: CX + rx * Math.cos(a), y: CY + ry * Math.sin(a), r: r(n) };
    });
    const ord = (n) => { const i = ORDEM.indexOf(n.id); return i < 0 ? 99 : i; };
    // o tamanho segue o peso em Ω, como o raio que o endpoint manda
    anel(ags.filter((n) => n.categoria === "guardiao").sort((a, b) => ord(a) - ord(b)), 520, 345, (n) => Math.max(34, Math.min(46, n.raio + 4)), 0);
    anel(ags.filter((n) => n.categoria === "semideus"), 285, 212, (n) => Math.max(28, Math.min(36, n.raio - 3)), Math.PI / 6);
    const resto = ags.filter((n) => n.categoria !== "guardiao" && n.categoria !== "semideus"), porLinha = 11;
    resto.forEach((n, i) => {
      const linha = Math.floor(i / porLinha), nesta = Math.min(porLinha, resto.length - linha * porLinha);
      pos[n.id] = { x: CX + ((i % porLinha) - (nesta - 1) / 2) * 106, y: 895 + linha * 100, r: 25 };
    });
    return { ags, pos, alt: 895 + Math.max(0, Math.ceil(resto.length / porLinha) - 1) * 100 + 75 };
  }

  /** O estado real de um agente: { tipo, texto }. Sem fonte, diz que não há dado. */
  function estadoDe(id, categoria, fila, pan, iris) {
    const meu = (t) => t && (categoria === "semideus"
      ? t.app === id || (t.category === "semideus" && String(t.title || "").includes(id))
      : t.category === (CATEGORIA[id] || id));
    if (fila) {
      if (meu(fila.active)) return { tipo: "trabalhando", texto: `na IA há ${Math.round(fila.active.duration_s || 0)}s` };
      const n = (fila.queue || []).filter(meu).length;
      if (n) return { tipo: "fila", texto: n > 1 ? `na fila (${n})` : "na fila" };
    }
    const semi = categoria === "semideus" && pan && (pan.semideuses || []).find((s) => s.app === id);
    if (semi) {
      const e = Number((semi.saude || {}).erros_ativos || 0);
      return e ? { tipo: "alerta", texto: `${e} erro${e > 1 ? "s" : ""} ativo${e > 1 ? "s" : ""}` } : { tipo: "vigiando", texto: "sem erro ativo" };
    }
    const g = id === "iris" ? iris && { ...iris.estado } : pan && (pan.agentes || []).find((a) => a.id === id);
    if (!g) return { tipo: "vazio", texto: categoria === "guardiao" || categoria === "semideus" || id === "iris" ? "sem dados ainda" : "" };
    if (g.pausado) return { tipo: "pausado", texto: "pausado" };
    const etapa = String(g.etapa || ""), quando = ha(g.atualizado_em);
    if (!etapa) return { tipo: "vazio", texto: "sem dados ainda" };
    if (/^(interrogando|cobrando|questionando)/.test(etapa)) return { tipo: "questionando", texto: "questionando" + quando };
    if (/^(vigiando|ocioso|em_paz)/.test(etapa)) return { tipo: "vigiando", texto: etapa.replace(/_/g, " ") + quando };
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
      const naFileira = p.y > 850 && q.y > 850;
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

  window.renderCenaOmega = function (data, st, tipos) {
    const grafo = data.grafo || {};
    if (!(grafo.nos || []).length) return '<p class="muted">Ligações entre agentes: sem dados ainda.</p>';
    const l = lugares(grafo.nos), u = (v) => `calc(${v.toFixed(1)}*var(--u))`;
    const repetidos = l.ags.map(curto).filter((x, i, t) => t.indexOf(x) !== i);
    const medalhoes = l.ags.map((n) => {
      const p = l.pos[n.id], apagado = st.pilarFiltro && n.pilar !== st.pilarFiltro, rosto = medalhao(n.id, { icone: n.icone, cor: cor(n.id) });
      return `<button type="button" class="om-ag ${esc(n.categoria)}${n.id === st.sel ? " sel" : ""}${apagado ? " apagado" : ""}" data-id="${esc(n.id)}" data-cat="${esc(n.categoria)}" onclick="omSelecionar(this.dataset.id)"
        style="left:${u(p.x)};top:${u(p.y - p.r)};--r:${p.r};--cor:${cor(n.id)}" title="${esc(n.nome)}: maturidade ${n.nota_pct}%, peso ${n.peso_global_pct}% em Ω">
        <span class="om-anel">${rosto}</span><b>${esc(repetidos.includes(curto(n)) && n.categoria !== "semideus" ? n.nome : curto(n))}</b><i class="om-epiteto"></i><span class="om-estado" data-estado="vazio"></span></button>`;
    }).join("");
    return `<div class="om-cena" id="omCena" style="height:${u(l.alt)}">
      <svg viewBox="0 0 ${L} ${l.alt}" aria-hidden="true"><defs><marker id="omSeta" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,1 L10,5 L0,9 z" fill="#7A6A50"/></marker></defs>
        <g>${ligacoes(data, l, st, tipos)}</g><g id="omFluxo"></g></svg>
      <div class="om-felipe" style="left:${u(CX)};top:${u(CY)}"><span class="om-foto"><img src="/static/olimpo/conselho/felipe-original.jpg" alt="Felipe, de costas, no centro do conselho"></span><span class="lapidado">Ω ${data.omega_pct}%</span></div>
      ${medalhoes}</div>`;
  };

  /** Faixa Íris e Gateway: por onde o pedido entra e quem está usando a fila agora. */
  window.renderFaixaOmega = () => (agendar(), `<div class="om-faixa" id="omFaixa">
      <button type="button" onclick="go('iris')">${medalhao("iris", { icone: "🌈", cor: "#b8862f", tam: 44 })}<span><b>Íris</b><span class="small" data-campo="iris">carregando…</span></span></button>
      <span class="om-fio" aria-hidden="true"></span>
      <button type="button" onclick="go('ai')">${medalhao("portao", { icone: "🛰️", cor: "#b8862f", tam: 44 })}<span><b>Gateway</b><span class="small" data-campo="fila">carregando…</span></span></button></div>`);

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
      if (el.textContent !== f.texto) el.textContent = f.texto;
      b.querySelector(".om-epiteto").textContent = epitetoDe(id);
    });
    // delegação real para o N2: linha com a contagem; corre só quando está em andamento
    const n2 = cena.querySelector('[data-id="conselho_n2"]'), g = document.getElementById("omFluxo");
    if (!g) return;
    const ponto = (b) => { const m = (v) => Number(/calc\(([\d.]+)/.exec(v)[1]), r = Number(b.style.getPropertyValue("--r")); return { x: m(b.style.left), y: m(b.style.top) + r, r }; };
    const andando = new Set(((pan || {}).delegacoes || []).filter((d) => d.status === "em_andamento").map((d) => d.origem));
    g.innerHTML = !n2 ? "" : ((pan || {}).agentes || []).filter((a) => Number((a.metricas || {}).n2_pendentes) > 0).map((a) => {
      const b = cena.querySelector(`[data-id="${CSS.escape(a.id)}"]`);
      if (!b) return "";
      const p = ponto(b), q = ponto(n2), n = Number(a.metricas.n2_pendentes), x = p.x + (p.x < CX ? -1 : 1) * 40;
      return `<path class="om-deleg${andando.has(a.id) ? " anda" : ""}" d="M${p.x},${p.y + p.r} Q${x},${q.y - 60} ${q.x},${q.y - q.r - 6}" marker-end="url(#omSeta)"><title>${esc(a.nome)}: ${n} delegação(ões) aberta(s) no Conselho N2</title></path>`;
    }).join("");
  }

  // ---- dados ao vivo: só com o Ômega ou o Olimpo aberto e a aba do navegador à vista
  const falhou = {}, pedido = {}, voando = {}, telas = { omega: pintar };
  const telaAberta = () => telas[location.hash.slice(1).split("?")[0]];
  const pintarTela = () => { const f = telaAberta(); if (f) f({ estado: estadoAgora, epiteto: epitetoDe, panteao: () => cache(PANTEAO) }); };
  let relogio = null;
  function buscar(rota, cada) {
    if (voando[rota] || Date.now() - Math.max(pedido[rota] || 0, ((window._gw || {})[rota] || {}).t || 0) < cada) return;
    voando[rota] = true; pedido[rota] = Date.now();
    api(rota).then(() => { falhou[rota] = false; }, () => { falhou[rota] = true; }).finally(() => { voando[rota] = false; pintarTela(); });
  }
  function tique() {
    if (!telaAberta()) { clearInterval(relogio); relogio = null; return; }
    if (document.hidden) return;
    buscar(FILA, FILA_MS - 200); if (telaAberta() === pintar || telaAberta() === telas.panteao) buscar(IRIS, 30000); buscar(PANTEAO, PESADO_MS);
  }
  function agendar() {
    setTimeout(() => { pintarTela(); tique(); }, 0);
    if (!relogio) relogio = setInterval(tique, FILA_MS);
  }
  document.addEventListener("pointerover", (ev) => {
    const cena = document.getElementById("omCena");
    if (!cena || !cena.contains(ev.target)) return;
    const b = ev.target.closest(".om-ag"), id = b && b.dataset.id;
    cena.classList.toggle("com-foco", Boolean(id));
    cena.querySelectorAll(".lig").forEach((p) => p.classList.toggle("perto", Boolean(id) && (p.dataset.de === id || p.dataset.para === id)));
  });
  window.olimpoAoVivo = (aba, pintarAba) => { telas[aba] = pintarAba; agendar(); };
})();
