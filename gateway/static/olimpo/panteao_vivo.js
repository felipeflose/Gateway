// Panteão: todos os agentes com rosto e estado real. O cartão completo de um guardião abre ao clicar nele.
// Guardiões e semideuses vêm de /v1/admin/panteao (a aba já busca); os demais, do grafo do Ômega, uma vez a cada 10 min.
(function () {
  "use strict";
  const GRAFO = "/v1/omega/grafo", ABA = { hercules_perf: "hercules" };
  let pan = {}, grafoT = 0, grafoOk = null;      // null: ainda carregando

  const curto = (n) => String(n || "").replace(/\s*\([^)]*\)/, (m) => (/performance/i.test(m) ? m : ""));
  const cartao = (id, cat, nome, epiteto, icone, extra = "") => `<button type="button" class="om-ag gal-ag${window._panteaoSel === id ? " sel" : ""}" data-id="${esc(id)}" data-cat="${esc(cat)}" style="--cor:var(--ag-${esc(id)},var(--ouro))">
    <span class="om-anel">${medalhao(id, { icone, tam: 84, cor: `var(--ag-${id},var(--ouro))` })}</span><b>${esc(curto(nome))}</b><i>${esc(epiteto || "")}</i><span class="om-estado"></span>${extra}</button>`;

  window.renderGaleria = function (el, d) {
    pan = d;
    const g = ((((window._gw || {})[GRAFO] || {}).d || {}).grafo?.nos || []).filter((n) => n.tipo === "agente" && !["guardiao", "semideus"].includes(n.categoria));
    const grupos = [
      ["Guardiões", (d.agentes || []).map((a) => cartao(a.id, "guardiao", a.nome, a.epiteto, a.icone, a.nota_slos_pct == null ? "" : `<small>metas <span class="lapidado">${esc(a.nota_slos_pct)}%</span></small>`))],
      ["Semideuses", (d.semideuses || []).map((s) => cartao(s.app, "semideus", s.nome, s.epiteto, s.icone))],
      ["Autônomos e camadas", g.map((n) => cartao(n.id, n.categoria, n.nome, "", n.icone))],
    ];
    const html = grupos.map(([t, l], i) => `<h3>${t}</h3><div class="gal">${l.join("") || `<p class="muted">${i === 2 && grafoOk === null ? "carregando…" : "sem dados ainda"}</p>`}</div>`).join("");
    if (el.dataset.html !== html) {      // o redesenho de 3 s não reinicia os anéis se nada mudou
      el.dataset.html = html; el.innerHTML = `<section class="card galeria">${html}</section>`;
      el.querySelectorAll(".gal-ag").forEach((b) => { b.onclick = () => abrir(b.dataset.id, b.dataset.cat); });
    }
    window.olimpoAoVivo("panteao", pintar);
    if (Date.now() - grafoT > 600000) { grafoT = Date.now(); const fim = (ok) => () => { grafoOk = ok; if (el.isConnected) window.renderGaleria(el, pan); }; api(GRAFO).then(fim(true), fim(false)); }
  };

  function abrir(id, cat) {
    if (cat === "guardiao") { window._panteaoSel = window._panteaoSel === id ? null : id; return render(true).then(() => { const c = document.getElementById("pan-cartao"); if (c && window._panteaoSel) c.scrollIntoView({ block: "start" }); }); }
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
  function pintar(vivo) { const g = document.querySelector(".galeria"); if (g) window.pintarEstados(g, vivo); }
})();
