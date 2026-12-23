// Panteão: todos os agentes com rosto e estado real. O cartão completo de um guardião abre ao clicar nele.
// Guardiões e semideuses vêm de /v1/admin/panteao (a aba já busca); os demais, do grafo do Ômega, uma vez a cada 10 min.
(function () {
  "use strict";
  const GRAFO = "/v1/omega/grafo", ABA = { hercules_perf: "hercules" };
  let pan = {}, grafoT = 0, grafoOk = null;      // null: ainda carregando

  const curto = (n) => String(n || "").replace(/\s*\([^)]*\)/, (m) => (/performance/i.test(m) ? m : ""));
  const cartao = (id, cat, nome, epiteto, icone, extra = "") => `<button type="button" class="om-ag gal-ag${window._panteaoSel === id ? " sel" : ""}" data-id="${esc(id)}" data-cat="${esc(cat)}" style="--cor:var(--ag-${esc(id)},var(--ouro))">
    <span class="om-anel">${medalhao(id, { icone, tam: 84, cor: `var(--ag-${id},var(--ouro))` })}</span><b>${esc(curto(nome))}</b><i>${esc(epiteto || "")}</i><span class="om-estado"></span>${extra}</button>`;

  // guardião e semideus têm estátua no nicho; quem não tem retrato fica no medalhão, com o ícone do sistema
  const nicho = (id, cat, nome, epiteto, icone, extra = "") => `<button type="button" class="om-ag gal-ag nicho" data-id="${esc(id)}" data-cat="${esc(cat)}" style="--cor:var(--ag-${esc(id)},var(--ouro))">
    <span class="nicho-arco"><img src="/static/olimpo/cena/${esc(id)}.jpg" alt="" loading="lazy" style="object-position:${window.enquadre(id)} 50%"></span><span class="om-anel">${medalhao(id, { nome, icone, tam: 66, cor: `var(--ag-${id},var(--ouro))` })}</span><b>${esc(curto(nome))}</b><i>${esc(epiteto || "")}</i><span class="om-estado"></span>${extra}</button>`;

  window.renderGaleria = function (el, d) {
    pan = d;
    const g = ((((window._gw || {})[GRAFO] || {}).d || {}).grafo?.nos || []).filter((n) => n.tipo === "agente" && !["guardiao", "semideus"].includes(n.categoria));
    const grupos = [
      ["Guardiões", (d.agentes || []).map((a) => (window.temCena(a.id) ? nicho : cartao)(a.id, "guardiao", a.nome, a.epiteto, a.icone, a.nota_slos_pct == null ? "" : `<small>metas <span class="lapidado">${esc(a.nota_slos_pct)}%</span></small>`))],
      ["Semideuses", (d.semideuses || []).map((s) => (window.temCena(s.app) ? nicho : cartao)(s.app, "semideus", s.nome, s.epiteto, s.icone))],
      ["Autônomos e camadas", g.map((n) => cartao(n.id, n.categoria, n.nome, "", n.icone))],
    ];
    const html = grupos.map(([t, l], i) => `<h2 class="gal-titulo">${t}</h2><div class="gal${i < 2 ? " nichos" : ""}">${l.join("") || `<p class="muted">${i === 2 && grafoOk === null ? "carregando…" : "sem dados ainda"}</p>`}</div>`).join("");
    const rg = d.resumo_global || {}, n = (v, r) => `<div><dd class="lapidado${v == null ? " sem-dado" : ""}">${v == null ? "sem dados ainda" : esc(v)}</dd><dt>${r}</dt></div>`;
    const topo = `<dl class="gal-num">${n(rg.ativos == null ? null : `${rg.ativos}/${rg.total_agentes}`, "guardiões ativos")}${n(rg.nota_slos_global_pct == null ? null : `${rg.nota_slos_global_pct}%`, "das metas")}${n(rg.delegacoes_pendentes, "esperando o N2")}</dl>`;
    if (el.querySelector(".gal-num") && el.querySelector(".gal-num").outerHTML !== topo) el.querySelector(".gal-num").outerHTML = topo;
    if (el.dataset.html !== html) {      // o redesenho de 3 s não reinicia os anéis se nada mudou
      el.dataset.html = html; el.innerHTML = `<section class="palco-cheio galeria">${topo}${html}<canvas aria-hidden="true"></canvas>${window.botaoRegistros("Cartões e controles")}</section>`;
      const jaVistos = el._vistos = el._vistos || new Set(); let ordem = 0;      // cascata: só entra em cena quem ainda não estava nela
      el.querySelectorAll(".gal-ag").forEach((b) => { if (!jaVistos.has(b.dataset.id)) { jaVistos.add(b.dataset.id); b.classList.add("entra"); b.style.setProperty("--i", ordem++); } b.onclick = () => window.abrirEstela(b.dataset.id, b.dataset.cat, b.querySelector("b").textContent, () => abrir(b.dataset.id, b.dataset.cat)); });
    }
    window.olimpoAoVivo("panteao", pintar);
    if (Date.now() - grafoT > 600000) { grafoT = Date.now(); const fim = (ok) => () => { grafoOk = ok; if (el.isConnected) window.renderGaleria(el, pan); }; api(GRAFO).then(fim(true), fim(false)); }
  };

  function abrir(id, cat) {
    if (cat === "guardiao") { window._panteaoSel = id; return render(true).then(() => window.abrirRegistros("#pan-cartao")); }
    if (cat === "semideus") { window._semiApp = id; return go("semideuses"); }
    const aba = ABA[id] || id;
    if (VIEWS[aba]) go(aba); else { window._om.sel = id; go("omega"); }      // sem aba própria: as métricas dele estão no Ômega
  }

  /** Pinta o estado nos cartões de `raiz`; serve à galeria e à tela Conversar. */
  window.pintarEstados = function (raiz, vivo) {
    raiz.querySelectorAll("[data-cat]").forEach((b) => {
      const e = vivo.estado(b.dataset.id, b.dataset.cat), el = b.querySelector(".om-estado"), texto = e.texto || (b.dataset.cat === "master" ? "" : "sem dados ainda");
      if (b.dataset.estado !== e.tipo) b.dataset.estado = el.dataset.estado = e.tipo;
      if (el.textContent !== texto) el.textContent = texto;
    });
  };
  /** Marca viva de cada medalhão de `raiz`, num canvas só. Serve à galeria e à tela Conversar. */
  const ligadas = new Map();
  window.acenderMedalhoes = function (nome, raiz, vivo) {
    const cv = raiz.querySelector("canvas"); if (!cv) return;
    let x = ligadas.get(nome);
    if (!x || x.cv !== cv) {
      x = { cv, ags: [], t0: 0, chegada: new WeakMap() }; ligadas.set(nome, x);
      x.cena = window.Palco.cena({ nome, canvas: cv, fps: () => (x.ags.some((a) => a.estado === "trabalhando" || a.estado === "alerta" || a.n) ? 30 : 24), quadro: (c, W, A, dt, t) => {
        if (!x.t0 || t - x.t0 > 1.5 || !dt) { x.t0 = t; medir(); }      // posições relidas de vez em quando: a grade pode mudar
        for (const a of x.ags) if (!dt || performance.now() > a.apos) window.marcaDoAgente(c, { ...a, t, oco: true });
      } });
    }
    const medir = () => { x.ags = [...raiz.querySelectorAll(".om-anel")].map((an) => { const b = an.closest("[data-id]"), r = an.offsetWidth / 2; let ox = 0, oy = 0;
      for (let e = an; e && e !== cv.offsetParent; e = e.offsetParent) { ox += e.offsetLeft; oy += e.offsetTop; }      // offset ignora a animação de entrada
      if (!x.chegada.has(b)) x.chegada.set(b, b.classList.contains("entra") ? performance.now() + 640 + 42 * Number(b.style.getPropertyValue("--i")) : 0);
      return { id: b.dataset.id, estado: b.dataset.pensa ? "trabalhando" : b.dataset.estado, n: x.vivo.tarefas(b.dataset.id, b.dataset.cat), x: ox + r, y: oy + r, r, apos: x.chegada.get(b) }; }); };
    x.vivo = vivo; medir(); x.t0 = 0; x.cena.acorda();
  };
  function pintar(vivo) { const g = document.querySelector(".galeria"); if (g) { window.pintarEstados(g, vivo); window.acenderMedalhoes("Panteão", g, vivo); } }
})();
