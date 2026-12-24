// Olimpo: a imagem aprovada pelo Felipe com os agentes dele ocupa a tela; o conselho se senta no arco de mármore embaixo.
// A imagem entra como veio: aqui só se enquadra e se acende luz em volta. Dados ao vivo: omega_cena.js (window.olimpoAoVivo).
(function () {
  "use strict";
  const FIGURAS = {
    egide: ["Égide"], jano: ["Jano"], caronte: ["Caronte"], prometeu: ["Prometeu"], mnemosine: ["Mnemosine"], nemesis: ["Nêmesis"], arquimedes: ["Arquimedes"], atlas: ["Atlas"], demeter: ["Deméter"], socrates: ["Sócrates"], cerbero: ["Cérbero"], odisseu: ["Odisseu"], hestia: ["Héstia"], hermes: ["Hermes"], argos: ["Argos"],
  };
  // o Olimpo é dos guardiões; os semideuses têm a casa deles (semideuses_casa.js)
  const CASA = { falador: "Orfeu", investigador: "Perseu", "obsidian-graph": "Dédalo", pilulas: "Pégaso", gateway: "Quíron", "mac-mini": "Talos" }, SEMIDEUSES = new Set(Object.keys(CASA));
  window.NOMES_AGENTES = { ...Object.fromEntries(Object.entries(FIGURAS).map(([id, [nome]]) => [id, nome])), ...CASA };
  window.SEMIDEUSES_IDS = SEMIDEUSES;
  const catDe = (id) => (SEMIDEUSES.has(id) ? "semideus" : "guardiao");

  window.abrirAgente = (id) => (SEMIDEUSES.has(id) ? abrirConversa(id) : go(id));

  const pct = (x) => `${esc(String(x).replace(".", ","))}%`;
  const ALTAR = 136, RX = 0.62;      // altura do altar no meio e raio do arco, em larguras de tela
  const queda = (x) => ALTAR * (1 - Math.sqrt(1 - (((x - 0.5) / RX) ** 2)));

  /** Os números de baixo: a mesma leitura viva das outras telas (Panteão e fila); o /olimpo só completa o que elas não trazem. */
  let ST = {};
  function numeros(pan, fila) {
    const rg = { ...(ST.resumo_global || {}), ...((pan || {}).resumo_global || {}) }, cor = (x, bom, med) => (x == null ? "" : x >= bom ? "bom" : x >= med ? "" : "ruim"), v = (x) => x ?? (ST.falta ? window.ESPERA : null), pc = (x) => (x == null ? v(null) : pct(x));
    window.hud("olimpo", [[pc(rg.nota_slos_global_pct), "metas dos guardiões", cor(rg.nota_slos_global_pct, 80, 55)], [pc(rg.score_arquitetura_pct), "arquitetura", cor(rg.score_arquitetura_pct, 80, 50)], [rg.ativos == null ? v(null) : `${rg.ativos}/${rg.total_agentes}`, "guardiões ativos"], [v((fila || {}).waiting ?? (ST.fila || {}).na_fila), "na fila de IA"], [v(rg.delegacoes_pendentes), "esperando o N2"]]);
  }
  /** `st` nulo: a cena sai na hora, antes de o servidor responder. */
  window.renderConselho = function (st) {
    const ids = Object.keys(FIGURAS); ST = st || { falta: true }; numeros();
    window.olimpoAoVivo("olimpo", pintar);
    return `<section class="palco-cheio conselho" style="--altar:${ALTAR}px">
      <div class="cons-foto"><img src="/static/olimpo/conselho/selfie.jpg" width="2000" height="1116" alt="Felipe com o conselho dos seus agentes no Olimpo"></div>
      <div class="cons-altar" aria-hidden="true"></div><canvas aria-hidden="true"></canvas>
      <div class="conselho-cena">${ids.map((id, i) => { const x = (i + 0.5) / ids.length; return `<button type="button" class="cons-ag" data-id="${id}" data-cat="${catDe(id)}" onclick="abrirEstela(this.dataset.id,this.dataset.cat,'${FIGURAS[id][0]}')" style="left:${(x * 100).toFixed(2)}%;top:${queda(x).toFixed(1)}px;--i:${Math.round(Math.abs(i - 6) * 2.2)};--cor:var(--ag-${id},var(--bronze))"><span class="om-anel">${medalhao(id, { nome: "", cor: `var(--ag-${id},var(--bronze))` })}</span><b>${FIGURAS[id][0]}</b><span class="om-estado"></span></button>`; }).join("")}</div>
      <p class="cons-ultimo" id="consUltimo"></p></section>`;
  };

  // ---- a luz por cima da cena, sem tocar em ninguém: sol que respira, fogo na tocha que a imagem já tem, ouro subindo
  const V = { canvas: null, cena: null, p: null, ags: [], golpes: [], foto: null, recortes: new Map() };
  window.conselhoTreme = (id, forte) => { if (V.canvas && V.canvas.isConnected && V.ags.some((a) => a.id === id)) V.golpes.push({ id, t: 0, f: forte ? 1 : 0.5 }); };
  /** Onde cada guardião está na imagem de 2000x1116: centro da cabeça e raio. Égide e Deméter não posaram; Felipe nunca se mexe. */
  const NA_FOTO = { argos: [290, 440, 104], hestia: [540, 545, 96], hermes: [668, 400, 88], mnemosine: [808, 372, 62], nemesis: [917, 366, 76], prometeu: [1054, 472, 92], socrates: [1181, 372, 78], arquimedes: [1452, 350, 70], odisseu: [1262, 640, 104], atlas: [1508, 540, 104], cerbero: [1702, 850, 150] };
  /** O recorte da própria imagem, de borda macia, desenhado por cima com um deslocamento mínimo: a figura respira, gesticula ou treme. */
  function recorte(id, e, dpr) {
    const chave = `${id}:${e.toFixed(3)}:${dpr}`; if (V.recortes.has(chave)) return V.recortes.get(chave); const img = document.querySelector(".cons-foto img"); if (!img || !img.complete || !img.naturalWidth) return null;
    const [x, y, r] = NA_FOTO[id], R = r * 1.7, k = document.createElement("canvas"), t = Math.ceil(R * 2 * e * dpr), n = img.naturalWidth / 2000, c = k.getContext("2d"); k.width = k.height = t;
    c.drawImage(img, (x - R) * n, (y - R) * n, R * 2 * n, R * 2 * n, 0, 0, t, t); const g = c.createRadialGradient(t / 2, t / 2, t * 0.24, t / 2, t / 2, t * 0.49); g.addColorStop(0, "#000"); g.addColorStop(1, "transparent"); c.globalCompositeOperation = "destination-in"; c.fillStyle = g; c.fillRect(0, 0, t, t);
    if (V.recortes.size > 40) V.recortes.clear(); V.recortes.set(chave, k); return k;
  }
  /** Quem mais aparece na imagem: a luz de um guardião não passa por cima do rosto do vizinho. */
  const VIZINHOS = [[446, 353, 84], [720, 170, 110], [1034, 304, 74], [1312, 361, 72], [1270, 63, 72], [1673, 224, 92]];
  const agindo = (a) => a.estado === "trabalhando" || a.estado === "questionando";
  /** A mesma régua do Ômega sobre cada figura: aura e anel que gira, feixe na IA, cone de vigia, luas da fila, vermelho no erro. */
  function figuras(c, t) {
    const P = window.Palco, F = V.foto, [, , e] = naFoto(0, 0), dpr = Math.min(2, devicePixelRatio || 1), lista = V.ags.filter((a) => NA_FOTO[a.id] && a.estado && a.estado !== "vazio" && a.estado !== "pausado"), [fx, fy] = naFoto(830, 800);
    c.save(); c.beginPath(); c.rect(F.x, F.y, F.l, F.a); c.clip();
    for (const a of lista) {
      const f = NA_FOTO[a.id], [x, y] = naFoto(f[0], f[1]), r = f[2] * e, esc = Math.max(0.9, Math.min(2.1, r / 24)), cor = P.corDe(a.id);
      if (agindo(a)) { P.aura(c, x, y + r * 0.6, r * (2.5 + 0.25 * Math.sin(t * 3 + a.fase * 6)), cor, 0.8); for (let i = 0; i < 12; i++) { const k = (t * 0.5 + i * 0.618) % 1, g = i * 2.399; P.luz(c, x + Math.cos(g) * r * 1.35, y + r * (1.2 - k * 3), 7 * esc * (1 - k) + 1, cor, Math.sin(k * Math.PI)); } }
      if (a.ia) window.feixeDeLuz(c, x, y - r, x, F.y, cor, t, a.fase, esc * 1.3);
      window.sinalDoEstado(c, { id: a.id, estado: a.estado, t, fase: a.fase, n: a.n, desde: a.desde, marca: true, x, y, r, e: esc });
    }
    for (const [x0, y0, r0] of [...Object.values(NA_FOTO), ...VIZINHOS]) { const [x, y] = naFoto(x0, y0); window.livraRosto(c, x, y, r0 * e * 1.1); }
    window.livraRosto(c, fx, fy, 160 * e, 360 * e); c.restore();      // o Felipe fica de fora
    // o gesto entra por baixo da luz: respira, olha, trabalha ou treme
    c.save(); c.beginPath(); c.rect(F.x, F.y, F.l, F.a); c.ellipse(fx, fy, 142 * e, 330 * e, 0, 0, 7); c.clip("evenodd"); c.globalCompositeOperation = "destination-over";
    for (const a of lista) {
      const f = NA_FOTO[a.id], im = recorte(a.id, e, dpr); if (!im) continue;
      const [x, y] = naFoto(f[0], f[1]), r = f[2] * e, R = r * 1.7, q = a.fase * 6.28; let dx = 0, dy = 0, giro = 0, s = 1;
      if (agindo(a)) { const g = Math.sin(t * 3.2 + q); giro = g * 0.06; dy = -Math.abs(g) * r * 0.1; s = 1.03; }
      else if (a.estado === "alerta") { dx = Math.sin(t * 47 + q) * r * 0.045; dy = Math.cos(t * 39) * r * 0.02; }
      else if (a.estado === "vigiando") { dx = Math.sin(t * 0.8 + q) * r * 0.045; s = 1 + 0.01 * Math.sin(t * 1.3 + q); }
      else { s = 1 + 0.016 * (0.5 + 0.5 * Math.sin(t * 0.95 + q)); dy = -r * 0.02 * Math.sin(t * 0.95 + q); }
      c.save(); c.translate(x + dx, y + dy); c.rotate(giro); c.scale(s, s); c.globalAlpha = 1; c.drawImage(im, -R, -R, R * 2, R * 2); c.restore();
    }
    c.restore();
  }
  /** Da imagem de 2000x1116 para a tela. */
  function naFoto(x, y) { const f = V.foto, e = f.l / 2000; return [f.x + x * e, f.y + y * e, e]; }
  function medir() {
    const o = V.canvas.getBoundingClientRect(), i = document.querySelector(".cons-foto").getBoundingClientRect(); V.foto = { x: i.left - o.left, y: i.top - o.top, l: i.width, a: i.height };
    for (const a of V.ags) { const r = a.b.querySelector(".om-anel").getBoundingClientRect(); a.r = r.width / 2; a.x = r.left - o.left + a.r; a.y = r.top - o.top + a.r; }
  }
  function quadro(c, W, A, dt, t) {
    if (!V.t0 || t - V.t0 > 1.5 || !dt) { V.t0 = t; medir(); }
    const P = window.Palco, r = (a, b) => a + Math.random() * (b - a), s = 0.5 + 0.5 * Math.sin(t * 0.5), F = V.foto, base = F.y + F.a, acesa = (V.ags.find((a) => a.id === "prometeu") || {}).estado === "trabalhando" ? 1.5 : 1;
    figuras(c, t);
    c.save(); c.beginPath(); c.rect(F.x, F.y, F.l, F.a); c.clip(); c.globalCompositeOperation = "lighter";
    const [sx, sy, e] = naFoto(60, 210); P.aura(c, sx, sy, 520 * e * (1 + s * 0.12), "#ffcf86", 0.3 + s * 0.22);      // o sol que já está na imagem, respirando
    c.fillStyle = "#ffdf9c"; for (let i = 0; i < 5; i++) { const a = 0.12 + i * 0.17 + Math.sin(t * 0.13 + i) * 0.05, l = 1500 * e; c.globalAlpha = 0.03 + 0.045 * Math.max(0, Math.sin(t * 0.4 + i * 1.7)); c.beginPath(); c.moveTo(sx, sy); c.lineTo(sx + Math.cos(a) * l, sy + Math.sin(a) * l); c.lineTo(sx + Math.cos(a + 0.07) * l, sy + Math.sin(a + 0.07) * l); c.fill(); }
    const [tx, ty] = naFoto(1040, 722); P.aura(c, tx, ty - 34 * e, 120 * e * acesa * (1 + Math.sin(t * 9) * 0.06), "#ff9a32", 0.5); P.fogo(c, tx, ty, 27 * e, 135 * e * acesa, "#ffd070", "#ff6a14", t * 1.2, 16);
    c.restore(); c.globalCompositeOperation = "source-over";
    if (dt && Math.random() < dt * 8) { const beira = Math.random() < 0.5; V.p.nasce({ x: beira ? r(0, W * 0.3) : r(W * 0.55, W), y: r(base * 0.55, base), vy: r(-70, -24), r: r(1.4, 3.8), dur: r(4, 7), cor: Math.random() < 0.3 ? "#fff0b8" : "#ffc23e", onda: r(4, 14) }); }
    if (dt && Math.random() < dt * 10) V.p.nasce({ x: tx + r(-12, 12) * e, y: ty - 60 * e, vx: r(-20, 20), vy: r(-120, -50), r: r(1, 2.4), dur: r(0.8, 1.6), cor: "#ff9a3c", onda: 8 });
    for (const a of V.ags) window.foraDoRosto(c, a.x, a.y, a.r, () => {
      if (a.ia && !NA_FOTO[a.id]) window.feixeDeLuz(c, a.x, a.y - a.r - 4, a.x, F.y, P.corDe(a.id), t, a.fase, 1.3);      // Égide e Deméter não posaram: o feixe sai do medalhão
      window.sinalDoEstado(c, { id: a.id, estado: a.estado, t, fase: a.fase, n: a.n, desde: a.desde, x: a.x, y: a.y, r: a.r });
    });
    V.golpes = V.golpes.filter((o) => { o.t += dt; const f = o.t / 1.4, a = V.ags.find((x) => x.id === o.id); if (f >= 1 || !a) return false; window.foraDoRosto(c, a.x, a.y, a.r, () => { P.aura(c, a.x, a.y, a.r * 3 * o.f + 20, "#ff2a1a", (1 - f) * 0.95); for (let i = 0; i < 2; i++) { const h = Math.max(0, f - i * 0.16); c.globalAlpha = 1 - f; c.strokeStyle = "#e01c14"; c.lineWidth = 8 * (1 - f) * o.f + 1; c.beginPath(); c.arc(a.x, a.y, a.r + h * 95 * o.f, 0, 7); c.stroke(); } }); return true; });
    c.globalCompositeOperation = "lighter"; V.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }

  function pintar(vivo) {
    const palco = document.querySelector(".conselho"); if (!palco) return;
    const cv = palco.querySelector("canvas"), bs = [...palco.querySelectorAll(".cons-ag")];
    bs.forEach((b) => {
      const id = b.dataset.id, e = vivo.estado(id, catDe(id)), el = b.querySelector(".om-estado"), curto = e.texto.split(" · ")[0];
      b.dataset.estado = el.dataset.estado = e.tipo; b.dataset.ia = e.ia ? "1" : ""; b.dataset.desde = e.desde || ""; if (el.textContent !== curto) el.textContent = curto;
      b.title = [vivo.epiteto(id), e.texto].filter(Boolean).join(": ");
    });
    numeros(vivo.panteao(), vivo.fila()); V.ags = bs.map((b, i) => ({ id: b.dataset.id, b, estado: b.dataset.estado, ia: b.dataset.ia, desde: Number(b.dataset.desde) || undefined, fase: (i * 0.618034) % 1, n: vivo.tarefas(b.dataset.id, b.dataset.cat) }));
    if (V.canvas !== cv) { V.canvas = cv; V.p = window.Palco.particulas(170); V.cena = window.Palco.cena({ nome: "Olimpo", canvas: cv, quadro }); }
    V.t0 = 0; V.cena.acorda();
// a última ação: a mais nova entre o registro dos guardiões e o log do Gateway, relido a cada 2 s
    const f = ((vivo.panteao() || {}).feed_autonomo || [])[0], l = vivo.log()[0], el = document.getElementById("consUltimo"), t = f ? Number(f.atualizado_em) || 0 : 0;
    const html = l && Number(l.ts) >= t ? `Última ação: ${window.fraseDoLog(l)}` : f ? `Última ação: <b>${esc(vivo.nome(f.agente))}</b> ${esc(f.acao_tomada || f.detalhe || "")} <time data-ha="${t}">há ${window.idadeDe(Date.now() / 1000 - t)}</time>` : vivo.panteao() ? "Última ação: sem dados ainda." : "", chave = l && Number(l.ts) >= t ? `l${l.id}` : `f${t}`;
    if (el.dataset.chave !== chave) { el.dataset.chave = chave; el.innerHTML = html; if (el.animate && !window.Palco.parado()) el.animate([{ background: "rgba(184,134,47,.35)" }, { background: "transparent" }], 1400); }
  }
})();
