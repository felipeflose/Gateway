// Casa dos semideuses: seis nichos altos, um por app, com a figura, o estado vivo e o resultado que os endpoints já calculam.
(function () {
  "use strict";
  const ORDEM = ["falador", "investigador", "obsidian-graph", "pilulas", "gateway", "mac-mini"], sem = "sem dados ainda", num = (x) => Number(x).toLocaleString("pt-BR");
  const V = { canvas: null, p: null, cena: null, no: null, lista: [], t0: 0 };
  let aberto = null, espera = false;      // espera: a cena saiu antes de o servidor responder
  /** São sempre os seis: quem o servidor não devolveu aparece com o nome e "sem dados ainda". Projeto sem imagem própria fica nos registros. */
  const casa = (lista) => [...ORDEM.map((app) => lista.find((s) => s.app === app) || { app, nome: window.NOMES_AGENTES[app], falta: true })];
  const valor = (v) => v ?? (espera ? window.ESPERA : null);
  const soma = (l, f) => { const v = l.map(f).filter((x) => x != null); return v.length ? num(v.reduce((a, b) => a + Number(b), 0)) : null; };
  const numeros = (l) => window.hud("semideuses", [[valor(soma(l, (s) => (s.maturidade || {}).metricas_ok)), "métricas na meta, somadas"], [valor(soma(l, (s) => (s.saude || {}).erros_ativos)), "erros ativos", l.some((s) => (s.saude || {}).erros_ativos > 0) ? "ruim" : ""], [valor(l.length ? num(l.length) : null), "projetos acompanhados"]]);

  function resultado(s) {
    const m = s.maturidade || {}, e = s.saude || {}, k = s.metricas || {};
    return [[m.nota_pct == null ? null : `${num(m.nota_pct)}%`, "maturidade"], [m.metricas_ok == null ? null : `${num(m.metricas_ok)}/${num(m.total_metricas ?? 100)}`, "métricas na meta"], [e.erros_ativos == null ? null : num(e.erros_ativos), "erros ativos", e.erros_ativos > 0], [k.concluidos_esteira_pct == null ? null : `${num(k.concluidos_esteira_pct)}%`, "entregue na esteira"]];
  }
  const dado = ([v, r, ruim]) => `<div><dd class="lapidado${v == null ? " sem-dado" : ""}"${ruim ? ' style="color:var(--bad)"' : ""}>${v == null ? (espera ? window.ESPERA : sem) : v}</dd><dt>${r}</dt></div>`;

  /** `lista` nula: a casa sai na hora, com os seis e sem número nenhum. */
  window.renderSemideuses = function (lista) {
    espera = !lista; lista = lista || []; V.lista = lista; numeros(lista); window.olimpoAoVivo("semideuses", pintar);
    return `<section class="palco-cheio semi-casa"><div class="semi-fila">${casa(lista).map((s, i) => {
      const n = (s.maturidade || {}).nivel || {}, falta = ((s.maturidade || {}).alavancas || [])[0], id = esc(s.app);
      return `<article class="semi-ag${aberto === s.app ? " aberto" : ""}" data-id="${id}" data-cat="semideus" style="--i:${i * 3};--cor:var(--ag-${id},var(--bronze))">
        <button type="button" class="semi-porta" aria-expanded="${aberto === s.app}" onclick="abrirSemi(this.parentNode)">${window.temCena(s.app) ? `<img src="/static/olimpo/cena/${id}.jpg" alt="" style="object-position:${window.enquadre(s.app, 0.3)} 50%"><img class="figura" src="/static/olimpo/cena/${id}.jpg" alt="" aria-hidden="true" style="object-position:${window.enquadre(s.app, 0.3)} 50%">` : ""}<span class="semi-nome"><b>${esc(s.nome)}</b><i>${esc(s.epiteto || "")}</i><span class="om-estado"></span></span></button>
        <div class="semi-placa">${(s.maturidade || {}).nota_pct == null ? "" : window.barra(s.maturidade.nota_pct / 100)}<dl>${resultado(s).map(dado).join("")}</dl><p class="semi-ultima"></p>
          <div class="semi-mais"><p>${n.nome ? `Nível ${esc((s.maturidade || {}).nivel_int)} de 5, ${esc(n.nome)}.` : espera ? "" : sem}${falta ? ` Para subir: ${esc(falta.nome.replace(/`/g, ""))}, hoje ${esc(falta.valor)}, meta ${esc(String(falta.meta).replace(/\.+$/, ""))}.` : ""}</p>
          <button type="button" class="selo" onclick="abrirConversa(this.closest('article').dataset.id)">Conversar</button>${s.falta ? "" : `<button type="button" class="semi-tudo" onclick="semiTudo(this.closest('article').dataset.id)">Ver tudo dele</button>`}</div></div></article>`;
    }).join("")}</div><canvas aria-hidden="true"></canvas></section>`;
  };
  window.abrirSemi = function (el) {
    aberto = el.classList.contains("aberto") ? null : el.dataset.id;
    for (const a of el.parentNode.children) { const s = a.dataset.id === aberto; a.classList.toggle("aberto", s); a.querySelector(".semi-porta").setAttribute("aria-expanded", s); }
    V.solta = performance.now() + 900;
  };
  window.focarSemi = function (app) {
    aberto = app || null;
    const no = document.querySelector(".semi-casa");
    if (no) for (const a of no.querySelectorAll(".semi-ag")) { const s = a.dataset.id === aberto; a.classList.toggle("aberto", s); a.querySelector(".semi-porta").setAttribute("aria-expanded", s); }
    V.solta = performance.now() + 900;
  };
  window.semiTudo = (app) => { window._semiApp = app; window._semiMatDim = "ALL"; return render(true).then(() => window.abrirRegistros("#semiCartoes")); };

  function pintar(vivo) {
    const no = document.querySelector(".semi-casa"); if (!no) return; window.pintarEstados(no, vivo); const novos = vivo.semideuses(), log = vivo.log(); if (novos.length) { espera = false; numeros(novos); }
    no.querySelectorAll(".semi-ag").forEach((b) => {
      const s = novos.find((x) => x.app === b.dataset.id); if (s) { const dl = b.querySelector("dl"), h = resultado(s).map(dado).join(""); if (dl.innerHTML !== h && dl.dataset.h !== h) { dl.dataset.h = h; dl.innerHTML = h; } }
      const e = log.find((x) => x.app === b.dataset.id || x.module === b.dataset.id), p = b.querySelector(".semi-ultima"), chave = e ? String(e.id) : log.length ? "0" : ""; if (p.dataset.chave === chave) return; p.dataset.chave = chave;
      p.innerHTML = e ? `Última ação: ${window.fraseDoLog(e)}` : log.length ? "Nenhuma ação dele nas 40 últimas do log." : "";
    });
    V.ags = [...no.querySelectorAll(".semi-ag")].map((b, i) => ({ b, id: b.dataset.id, estado: b.dataset.estado, ia: b.dataset.ia, desde: Number(b.dataset.desde) || undefined, fase: (i * 0.618034) % 1, n: vivo.tarefas(b.dataset.id, "semideus") }));
    const cv = no.querySelector("canvas"); if (V.canvas !== cv) { V.canvas = cv; V.p = window.Palco.particulas(140); V.cena = window.Palco.cena({ nome: "Semideuses", canvas: cv, quadro }); } V.t0 = 0; V.cena.acorda();
  }
  /** Cada nicho responde ao estado pela régua do Ômega (assinaturas.js); quem age solta pó da cor dele, quem tem erro solta brasa. */
  function quadro(c, W, A, dt, t) {
    if (!V.t0 || t - V.t0 > 1.5 || !dt || performance.now() < (V.solta || 0)) { V.t0 = t; const o = V.canvas.getBoundingClientRect(); for (const a of V.ags) { const d = a.b.querySelector(".semi-porta"), r = d.getBoundingClientRect(), b = d.clientLeft, img = d.querySelector("img"), l = d.clientWidth, h = d.clientHeight; Object.assign(a, { x: r.left - o.left + b, y: r.top - o.top + d.clientTop, l, a: h, R: Math.min(194, l / 2), fim: 0.74, rosto: window.rostoNoNicho(a.id, img, l, h) }); } }
    const r = (a, b) => a + Math.random() * (b - a);
    for (const a of V.ags) {
      window.nichoVivo(c, a, { ...a, t }); const forte = a.estado === "trabalhando" || a.estado === "questionando" ? 1 : a.estado === "alerta" ? 0.9 : a.estado === "fila" ? 0.4 : 0.12;
      if (dt && Math.random() < dt * 9 * forte) V.p.nasce({ x: a.x + r(0.08, 0.92) * a.l, y: a.y + a.a * 0.7, vy: r(-90, -30), r: r(1.4, 3.8), dur: r(2, 4), cor: a.estado === "alerta" ? (Math.random() < 0.5 ? "#ff8a3c" : "#ff3b1c") : Math.random() < 0.4 ? "#ffd05a" : window.Palco.corDe(a.id), onda: r(4, 12) });
    }
    c.globalCompositeOperation = "lighter";
    V.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }
})();
