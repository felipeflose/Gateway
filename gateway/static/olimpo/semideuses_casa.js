// Casa dos semideuses: seis nichos altos, um por app, com a figura, o estado vivo e o resultado que os endpoints já calculam.
(function () {
  "use strict";
  const ORDEM = ["falador", "investigador", "obsidian-graph", "pilulas", "gateway", "mac-mini"], sem = "sem dados ainda", num = (x) => Number(x).toLocaleString("pt-BR");
  const V = { canvas: null, p: null, cena: null, no: null, lista: [], t0: 0 };
  let aberto = null;
  /** São sempre os seis: quem o servidor não devolveu aparece com o nome e "sem dados ainda". Projeto sem imagem própria fica nos registros. */
  const casa = (lista) => [...ORDEM.map((app) => lista.find((s) => s.app === app) || { app, nome: window.NOMES_AGENTES[app], falta: true })];
  const soma = (l, f) => { const v = l.map(f).filter((x) => x != null); return v.length ? num(v.reduce((a, b) => a + Number(b), 0)) : null; };
  const numeros = (l) => window.hud("semideuses", [[soma(l, (s) => (s.maturidade || {}).metricas_ok), "métricas na meta, somadas"], [soma(l, (s) => (s.saude || {}).erros_ativos), "erros ativos", l.some((s) => (s.saude || {}).erros_ativos > 0) ? "ruim" : ""], [num(l.length), "projetos acompanhados"]]);

  function resultado(s) {
    const m = s.maturidade || {}, e = s.saude || {}, k = s.metricas || {};
    return [[m.nota_pct == null ? null : `${num(m.nota_pct)}%`, "maturidade"], [m.metricas_ok == null ? null : `${num(m.metricas_ok)}/${num(m.total_metricas ?? 100)}`, "métricas na meta"], [e.erros_ativos == null ? null : num(e.erros_ativos), "erros ativos", e.erros_ativos > 0], [k.concluidos_esteira_pct == null ? null : `${num(k.concluidos_esteira_pct)}%`, "entregue na esteira"]];
  }
  const dado = ([v, r, ruim]) => `<div><dd class="lapidado${v == null ? " sem-dado" : ""}"${ruim ? ' style="color:var(--bad)"' : ""}>${v == null ? sem : v}</dd><dt>${r}</dt></div>`;

  window.renderSemideuses = function (lista) {
    V.lista = lista; numeros(lista); window.olimpoAoVivo("semideuses", pintar);
    return `<section class="palco-cheio semi-casa"><div class="semi-fila">${casa(lista).map((s, i) => {
      const n = (s.maturidade || {}).nivel || {}, falta = ((s.maturidade || {}).alavancas || [])[0], id = esc(s.app);
      return `<article class="semi-ag${aberto === s.app ? " aberto" : ""}" data-id="${id}" data-cat="semideus" style="--i:${i * 3};--cor:var(--ag-${id},var(--bronze))">
        <button type="button" class="semi-porta" aria-expanded="${aberto === s.app}" onclick="abrirSemi(this.parentNode)">${window.temCena(s.app) ? `<img src="/static/olimpo/cena/${id}.jpg" alt="" style="object-position:${window.enquadre(s.app, 0.3)} 50%"><img class="figura" src="/static/olimpo/cena/${id}.jpg" alt="" aria-hidden="true" style="object-position:${window.enquadre(s.app, 0.3)} 50%"><u class="pulso" aria-hidden="true"></u>` : ""}<span class="semi-nome"><b>${esc(s.nome)}</b><i>${esc(s.epiteto || "")}</i><span class="om-estado"></span></span></button>
        <div class="semi-placa">${(s.maturidade || {}).nota_pct == null ? "" : window.barra(s.maturidade.nota_pct / 100)}<dl>${resultado(s).map(dado).join("")}</dl><p class="semi-ultima"></p>
          <div class="semi-mais"><p>${n.nome ? `Nível ${esc((s.maturidade || {}).nivel_int)} de 5, ${esc(n.nome)}.` : sem}${falta ? ` Para subir: ${esc(falta.nome.replace(/`/g, ""))}, hoje ${esc(falta.valor)}, meta ${esc(String(falta.meta).replace(/\.+$/, ""))}.` : ""}</p>
          <button type="button" class="selo" onclick="abrirConversa(this.closest('article').dataset.id)">Conversar</button>${s.falta ? "" : `<button type="button" class="semi-tudo" onclick="semiTudo(this.closest('article').dataset.id)">Ver tudo dele</button>`}</div></div></article>`;
    }).join("")}</div><canvas aria-hidden="true"></canvas></section>`;
  };
  window.abrirSemi = function (el) {
    aberto = el.classList.contains("aberto") ? null : el.dataset.id;
    for (const a of el.parentNode.children) { const s = a.dataset.id === aberto; a.classList.toggle("aberto", s); a.querySelector(".semi-porta").setAttribute("aria-expanded", s); }
    V.solta = performance.now() + 900;
  };
  window.semiTudo = (app) => { window._semiApp = app; window._semiMatDim = "ALL"; return render(true).then(() => window.abrirRegistros("#semiCartoes")); };

  function pintar(vivo) {
    const no = document.querySelector(".semi-casa"); if (!no) return; window.pintarEstados(no, vivo); const novos = vivo.semideuses(), log = vivo.log(); if (novos.length) numeros(novos);
    no.querySelectorAll(".semi-ag").forEach((b) => {
      const s = novos.find((x) => x.app === b.dataset.id); if (s) { const dl = b.querySelector("dl"), h = resultado(s).map(dado).join(""); if (dl.innerHTML !== h && dl.dataset.h !== h) { dl.dataset.h = h; dl.innerHTML = h; } }
      const e = log.find((x) => x.app === b.dataset.id || x.module === b.dataset.id), p = b.querySelector(".semi-ultima"), chave = e ? String(e.id) : log.length ? "0" : ""; if (p.dataset.chave === chave) return; p.dataset.chave = chave;
      p.innerHTML = e ? `Última ação: ${window.fraseDoLog(e)}` : log.length ? "Nenhuma ação dele nas 40 últimas do log." : "";
    });
    V.ags = [...no.querySelectorAll(".semi-ag")].map((b) => ({ b, id: b.dataset.id, estado: b.dataset.estado || b.querySelector(".om-estado").dataset.estado, n: vivo.tarefas(b.dataset.id, "semideus") }));
    const cv = no.querySelector("canvas"); if (V.canvas !== cv) { V.canvas = cv; V.p = window.Palco.particulas(140); V.cena = window.Palco.cena({ nome: "Semideuses", canvas: cv, quadro }); } V.t0 = 0; V.cena.acorda();
  }
  /** Pó de ouro na cor de cada um, mais denso em quem trabalha; quem tem erro ativo solta brasa. */
  function quadro(c, W, A, dt, t) {
    if (!V.t0 || t - V.t0 > 1.5 || !dt || performance.now() < (V.solta || 0)) { V.t0 = t; const o = V.canvas.getBoundingClientRect(); for (const a of V.ags) { const r = a.b.getBoundingClientRect(); Object.assign(a, { x: r.left - o.left, y: r.top - o.top, l: r.width, h: r.height }); } }
    const P = window.Palco, r = (a, b) => a + Math.random() * (b - a);
    for (const a of V.ags) {
      const forte = a.estado === "trabalhando" ? 1 : a.estado === "fila" ? 0.55 : a.estado === "alerta" ? 0.7 : 0.22, cor = a.estado === "alerta" ? "#ff4a2a" : P.corDe(a.id);
      c.globalCompositeOperation = "lighter"; P.aura(c, a.x + a.l / 2, a.y + a.h * 0.62, a.l * 0.55, cor, 0.1 + 0.16 * forte * (0.6 + 0.4 * Math.sin(t * 1.6 + a.x)));
      if (dt && Math.random() < dt * 5 * forte) V.p.nasce({ x: a.x + r(0.08, 0.92) * a.l, y: a.y + a.h * 0.66, vy: r(-60, -22), r: r(1.2, 3.4), dur: r(2.5, 4.5), cor: Math.random() < 0.5 ? "#ffd05a" : cor, onda: r(4, 12) });
    }
    V.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }
})();
