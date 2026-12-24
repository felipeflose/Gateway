// Panteão: todos os agentes com rosto e estado real. O cartão completo de um guardião abre ao clicar nele.
// Guardiões e semideuses vêm de /v1/admin/panteao (a aba já busca); os demais, do grafo do Ômega, uma vez a cada 10 min.
(function () {
  "use strict";
  const GRAFO = "/v1/omega/grafo", ABA = { hercules_perf: "hercules" };
  let pan = {}, grafoT = 0, grafoOk = null;      // null: ainda carregando

  const curto = (n) => String(n || "").replace(/\s*\([^)]*\)/, (m) => (/performance/i.test(m) ? m : ""));
  const cartao = (id, cat, nome, epiteto, icone, extra = "") => `<button type="button" class="om-ag gal-ag${window._panteaoSel === id ? " sel" : ""}" data-id="${esc(id)}" data-cat="${esc(cat)}" style="--cor:var(--ag-${esc(id)},var(--bronze))">
    <b>${esc(curto(nome))}</b><span class="om-estado"></span>${extra}</button>`;

  // guardião tem estátua no nicho, uma vez só; quem não tem retrato fica com o nome na pedra
  const nicho = (id, cat, nome, epiteto, icone, extra = "") => `<button type="button" class="om-ag gal-ag nicho" data-id="${esc(id)}" data-cat="${esc(cat)}" title="${esc(epiteto || "")}" style="--cor:var(--ag-${esc(id)},var(--bronze))">
    <span class="nicho-arco">${["", "figura"].map((k) => `<img class="${k}" src="/static/olimpo/cena/${esc(id)}.jpg" alt="" style="object-position:${window.enquadre(id)} 50%">`).join("")}</span><b>${esc(curto(nome))}</b><span class="om-estado"></span>${extra}</button>`;

  const FILEIRA = ["cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates", "jano", "caronte"];      // a ordem do servidor: ninguém troca de nicho quando ele responde
  /** Sem leitura nenhuma ainda: os treze guardiões nos nichos, sem número. */
  const semLeitura = () => ({ espera: true, agentes: Object.entries(window.NOMES_AGENTES || {}).filter(([id]) => !window.SEMIDEUSES_IDS.has(id)).map(([id, nome]) => ({ id, nome })).sort((a, b) => FILEIRA.indexOf(a.id) - FILEIRA.indexOf(b.id)) });
  window.renderGaleria = function (el, d) {
    pan = d = d || semLeitura();
    const g = ((((window._gw || {})[GRAFO] || {}).d || {}).grafo?.nos || []).filter((n) => n.tipo === "agente" && !["guardiao", "semideus"].includes(n.categoria));
    const grupos = [
      ["Guardiões", (d.agentes || []).map((a) => (window.temCena(a.id) ? nicho : cartao)(a.id, "guardiao", a.nome, a.epiteto, a.icone, a.nota_slos_pct == null ? (d.espera ? `<small>metas ${window.ESPERA}</small>` : "") : `<small>metas ${esc(String(a.nota_slos_pct).replace(".", ","))}%</small>${window.barra(a.nota_slos_pct / 100, a.nota_slos_pct < 55 ? "var(--ruim)" : a.nota_slos_pct < 80 ? "var(--medio)" : "")}`))],
      ["Autônomos e camadas", g.map((n) => cartao(n.id, n.categoria, n.nome, "", n.icone))],
    ];
    const html = grupos.map(([t, l], i) => `<h2 class="gal-titulo">${t}</h2><div class="gal${i < 1 ? " nichos" : ""}">${l.join("") || `<p class="muted">${i === 1 && grafoOk === null ? "carregando…" : "sem dados ainda"}</p>`}</div>`).join("");
    const rg = d.resumo_global || {}, pct = (v) => (v == null ? null : `${String(v).replace(".", ",")}%`);
    const v = (x) => x ?? (d.espera ? window.ESPERA : null); window.hud("panteao", [[v(rg.ativos == null ? null : `${rg.ativos}/${rg.total_agentes}`), "guardiões ativos"], [v(pct(rg.nota_slos_global_pct)), "metas dos guardiões"], [v(rg.delegacoes_pendentes), "esperando o N2"]]);
    if (el.dataset.html !== html) {      // o redesenho de 3 s não reinicia os anéis se nada mudou
      el.dataset.html = html; el.innerHTML = `<section class="palco-cheio galeria">${html}<canvas aria-hidden="true"></canvas></section>`;
      el.querySelectorAll(".gal-ag").forEach((b) => { b.onclick = () => window.abrirEstela(b.dataset.id, b.dataset.cat, b.querySelector("b").textContent, () => abrir(b.dataset.id, b.dataset.cat)); });
    }
    window.olimpoAoVivo("panteao", pintar);
    if (!d.espera && Date.now() - grafoT > 600000) { grafoT = Date.now(); const fim = (ok) => () => { grafoOk = ok; if (el.isConnected) window.renderGaleria(el, pan); }; api(GRAFO).then(fim(true), fim(false)); }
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
      b.dataset.ia = e.ia ? "1" : ""; b.dataset.desde = e.desde || "";
      if (el.textContent !== texto) el.textContent = texto;
    });
  };
  // ---- a luz dos nichos: a régua do Ômega (assinaturas.js) num canvas só
  const V = { cv: null, cena: null, ags: [], t0: 0 };
  function quadro(c, W, A, dt, t) {
    if (!V.t0 || t - V.t0 > 1.5 || !dt) { V.t0 = t; const o = V.cv.getBoundingClientRect(); for (const a of V.ags) { const n = a.b.querySelector(".nicho-arco"), r = n.getBoundingClientRect(), l = n.clientWidth, h = n.clientHeight; Object.assign(a, { x: r.left - o.left + n.clientLeft, y: r.top - o.top + n.clientTop, l, a: h, R: l / 2, rosto: window.rostoNoNicho(a.id, n.querySelector("img"), l, h) }); } }      // relido de vez em quando: a grade pode mudar
    const topo = V.cv.getBoundingClientRect().top; for (const a of V.ags) if (a.y + topo < innerHeight && a.y + a.a + topo > 0) window.nichoVivo(c, a, { ...a, t });
  }
  function pintar(vivo) {
    const g = document.querySelector(".galeria"); if (!g) return; window.pintarEstados(g, vivo); const cv = g.querySelector("canvas");
    V.ags = [...g.querySelectorAll(".nicho")].map((b, i) => ({ b, id: b.dataset.id, estado: b.dataset.estado, ia: b.dataset.ia, desde: Number(b.dataset.desde) || undefined, fase: (i * 0.618034) % 1, n: vivo.tarefas(b.dataset.id, b.dataset.cat) }));
    if (V.cv !== cv) { V.cv = cv; V.cena = window.Palco.cena({ nome: "Panteão", canvas: cv, quadro }); } V.t0 = 0; V.cena.acorda();
  }
})();
