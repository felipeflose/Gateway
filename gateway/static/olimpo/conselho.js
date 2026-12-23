// Cena do conselho no Olimpo: Felipe de costas diante dos 19 agentes dele. A imagem é a do pacote, sem montagem;
// aqui entram só o nome, o estado real e o clique em cada figura. Dados ao vivo: omega_cena.js (window.olimpoAoVivo).
(function () {
  "use strict";
  // onde o nome de cada figura fica na imagem de 1280x720 (centro da etiqueta)
  const FIGURAS = {
    egide: ["Égide", 92, 262, 1], prometeu: ["Prometeu", 196, 238, 1], mnemosine: ["Mnemosine", 268, 268, 1], nemesis: ["Nêmesis", 356, 240, 1],
    arquimedes: ["Arquimedes", 424, 278, 1], atlas: ["Atlas", 528, 512], demeter: ["Deméter", 646, 262, 1], socrates: ["Sócrates", 712, 236, 1],
    "mac-mini": ["Talos", 769, 138], falador: ["Orfeu", 770, 266, 1], investigador: ["Perseu", 862, 244, 1], "obsidian-graph": ["Dédalo", 938, 266, 1],
    pilulas: ["Pégaso", 1040, 222], gateway: ["Quíron", 1172, 258], cerbero: ["Cérbero", 176, 664], odisseu: ["Odisseu", 348, 574],
    hestia: ["Héstia", 806, 556], hermes: ["Hermes", 934, 604], argos: ["Argos", 1076, 668],
  };
  // rosto de cada figura na imagem (centro e raio), onde a aura aparece
  const ROSTO = {
    egide: [103, 294, 22], prometeu: [203, 293, 20], mnemosine: [275, 292, 18], nemesis: [347, 291, 18], arquimedes: [429, 306, 18], atlas: [531, 364, 25], demeter: [641, 287, 18], socrates: [714, 293, 18], "mac-mini": [770, 164, 28],
    falador: [767, 291, 17], investigador: [857, 284, 19], "obsidian-graph": [940, 291, 17], pilulas: [1012, 284, 27], gateway: [1153, 292, 22], cerbero: [192, 440, 46], odisseu: [349, 342, 24], hestia: [797, 337, 21], hermes: [929, 333, 23], argos: [1074, 335, 28],
  };
  const SEMIDEUSES = new Set(["falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"]);
  window.NOMES_AGENTES = Object.fromEntries(Object.entries(FIGURAS).map(([id, [nome]]) => [id, nome]));
  window.SEMIDEUSES_IDS = SEMIDEUSES;
  const catDe = (id) => (SEMIDEUSES.has(id) ? "semideus" : "guardiao");

  window.abrirAgente = (id) => (SEMIDEUSES.has(id) ? abrirConversa(id) : go(id));

  const num = (rotulo, valor, cor) => `<div><dt>${rotulo}</dt><dd class="lapidado${valor === "sem dados ainda" ? " sem-dado" : ""}"${cor ? ` style="color:${cor}"` : ""}>${valor}</dd></div>`;
  const pct = (x) => (x == null ? "sem dados ainda" : `${esc(x)}%`);

  window.renderConselho = function (st) {
    const rg = st.resumo_global || {}, fila = st.fila || {}, cor = (x, bom, med) => (x == null ? "" : x >= bom ? "var(--ok)" : x >= med ? "var(--warn)" : "var(--bad)");
    window.olimpoAoVivo("olimpo", pintar);
    return `<section class="conselho card">
      <div class="conselho-cena"><img src="/static/olimpo/conselho/agentes-v1.jpg" width="1280" height="720" alt="Felipe, de costas, diante do conselho dos seus agentes"><canvas aria-hidden="true"></canvas>
        ${Object.entries(FIGURAS).map(([id, [nome, x, y, fundo]]) => `<button type="button" class="cons-ag${fundo ? " fundo" : ""}" data-id="${id}" onclick="abrirAgente(this.dataset.id)" style="left:${(x / 12.8).toFixed(2)}%;top:${(y / 7.2).toFixed(2)}%;--cor:var(--ag-${id},var(--ouro))">${medalhao(id, { nome: "", tam: 40, cor: `var(--ag-${id},var(--ouro))` })}<b>${nome}</b><span class="om-estado"></span></button>`).join("")}
      </div>
      <div class="conselho-faixa"><video src="/static/olimpo/fundo/conselho.mp4" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
        <dl>${num("Metas dos guardiões", pct(rg.nota_slos_global_pct), cor(rg.nota_slos_global_pct, 80, 55))}${num("Arquitetura", pct(rg.score_arquitetura_pct), cor(rg.score_arquitetura_pct, 80, 50))}
          ${num("Guardiões ativos", rg.ativos == null ? "sem dados ainda" : `${rg.ativos}/${rg.total_agentes}`)}${num("Na fila de IA", fila.na_fila ?? "sem dados ainda")}${num("Esperando o N2", rg.delegacoes_pendentes ?? "sem dados ainda")}</dl>
        <p class="cons-ultimo" id="consUltimo"></p></div></section>`;
  };

  // ---- a cena viva por cima da imagem, sem tocar nela: luz, fogo nas fontes que ela já tem e o estado de cada um
  const V = { canvas: null, cena: null, p: null, ags: [], golpes: [] };
  window.conselhoTreme = (id, forte) => { if (ROSTO[id] && V.canvas && V.canvas.isConnected) V.golpes.push({ id, t: 0, f: forte ? 1 : 0.5 }); };
  const FELIPE = [[604, 480], [600, 420], [612, 385], [641, 372], [672, 383], [684, 420], [680, 482], [735, 512], [762, 545], [781, 625], [776, 720], [504, 720], [499, 610], [522, 540], [550, 508]];      // contorno dele na imagem
  function quadro(c, W, A, dt, t) {
    const P = window.Palco, r = (a, b) => a + Math.random() * (b - a), forca = Object.fromEntries(V.ags.map((a) => [a.id, a.estado])); c.scale(W / 1280, A / 720);
    // luz do dia respirando: a cena clareia e escurece devagar, com raios entre as colunas
    const s = 0.5 + 0.5 * Math.sin(t * 0.55), g = c.createLinearGradient(0, 0, 0, 720); g.addColorStop(0, `rgba(255,205,120,${0.05 + s * 0.2})`); g.addColorStop(0.6, `rgba(255,190,100,${0.03 + s * 0.09})`); g.addColorStop(1, `rgba(40,20,8,${0.2 - s * 0.12})`); c.fillStyle = g; c.fillRect(0, 0, 1280, 720);
    c.save(); c.beginPath(); c.rect(0, 0, 1280, 720); FELIPE.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.closePath(); c.clip("evenodd");      // por trás dele
    c.globalCompositeOperation = "lighter"; c.fillStyle = "#ffd890";
    [[90, 0.3], [270, 0], [400, 1.3], [640, 2.1], [905, 0.8], [1010, 2.9], [1150, 1.7]].forEach(([x, f]) => { const d = Math.sin(t * 0.16 + f) * 26; c.globalAlpha = 0.05 + 0.1 * Math.max(0, Math.sin(t * 0.45 + f * 2)); c.beginPath(); c.moveTo(x + d, 60); c.lineTo(x + 58 + d, 60); c.lineTo(x + 250 + d * 1.6, 720); c.lineTo(x + 60 + d * 1.6, 720); c.fill(); });
    // tocha de Prometeu, braseiro de Héstia, lanterna de Sócrates e a esfera do Atlas
    const k = (id) => (forca[id] === "trabalhando" ? 1.5 : forca[id] === "pausado" ? 0.35 : 1), tr = Math.sin(t * 9) * 0.06 + Math.sin(t * 23) * 0.04;
    P.aura(c, 169, 266, 62 * k("prometeu") * (1 + tr), "#ff9a32", 0.75); P.fogo(c, 170, 284, 11, 58 * k("prometeu"), "#ffd070", "#ff6a14", t * 1.3, 16);
    P.aura(c, 742, 418, 120 * k("hestia") * (1 + tr), "#ff8a28", 0.7); P.fogo(c, 742, 436, 34, 92 * k("hestia"), "#ffb347", "#ff4c0c", t * 1.1, 20);
    P.aura(c, 688, 318, 34 * k("socrates") * (1 - tr), "#ffc04a", 0.8); P.aura(c, 525, 283, 78 + 10 * Math.sin(t * 1.4), "#ffb83c", 0.5 * k("atlas"));
    c.strokeStyle = "#ffe2a0"; for (let i = 0; i < 3; i++) { c.globalAlpha = 0.5; c.lineWidth = 2; c.beginPath(); c.ellipse(525, 283, 66, 66 * Math.abs(Math.cos(t * 0.5 + i)), i * 1.05 + 0.3, 0, 7); c.stroke(); }
    // pó de ouro subindo do chão e fagulhas do fogo
    if (dt && Math.random() < dt * 42) V.p.nasce({ x: r(20, 1260), y: r(520, 720), vy: r(-75, -28), r: r(1.6, 4.2), dur: r(3.5, 6), cor: Math.random() < 0.3 ? "#fff0b8" : "#ffc23e", onda: r(4, 14) });
    if (dt && Math.random() < dt * 9) V.p.nasce({ x: 742 + r(-26, 26), y: 410, vx: r(-20, 20), vy: r(-130, -60), r: r(1, 2.4), dur: r(0.8, 1.8), cor: "#ff9a3c", onda: 8 });
    // Felipe preside: o círculo de luz do chão respira aos pés dele
    for (let i = 0; i < 3; i++) { const f = (t * 0.16 + i / 3) % 1; c.globalAlpha = (1 - f) * 0.55; c.strokeStyle = "#ffd577"; c.lineWidth = 5 * (1 - f) + 1; c.beginPath(); c.ellipse(640, 640, 120 + f * 460, 34 + f * 130, 0, 0, 7); c.stroke(); }
    P.aura(c, 640, 470, 190 + 16 * Math.sin(t * 0.55), "#ffcf70", 0.34 + 0.12 * s); c.restore(); c.globalCompositeOperation = "source-over";
    for (const a of V.ags) { const q = ROSTO[a.id]; if (q) window.marcaDoAgente(c, { id: a.id, x: q[0], y: q[1], r: q[2] * 1.15, t, oco: true, estado: a.estado === "vigiando" ? "calmo" : a.estado, n: a.n }); }
    for (const a of V.ags) { const q = ROSTO[a.id]; if (q && a.estado === "vigiando") window.foraDoRosto(c, q[0], q[1], q[2], () => P.aura(c, q[0], q[1], q[2] * (2.1 + 0.25 * Math.sin(t * 1.3 + q[0])), P.corDe(a.id), 0.6 + 0.25 * Math.sin(t * 1.3 + q[0]))); }
    V.golpes = V.golpes.filter((o) => { o.t += dt; const f = o.t / 1.4, [x, y, z] = ROSTO[o.id]; if (f >= 1) return false; window.foraDoRosto(c, x, y, z, () => P.aura(c, x, y, z * 3.4 * o.f + 20, "#ff2a1a", (1 - f) * 0.95)); for (let i = 0; i < 2; i++) { const h = Math.max(0, f - i * 0.16); c.globalAlpha = 1 - f; c.strokeStyle = "#e01c14"; c.lineWidth = 8 * (1 - f) * o.f + 1; c.beginPath(); c.arc(x, y, z + h * 95 * o.f, 0, 7); c.stroke(); } return true; });
    c.globalCompositeOperation = "lighter"; V.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }

  function pintar(vivo) {
    const cena = document.querySelector(".conselho-cena");
    if (!cena) return;
    cena.querySelectorAll(".cons-ag").forEach((b) => {
      const id = b.dataset.id, e = vivo.estado(id, catDe(id)), el = b.querySelector(".om-estado");
      b.dataset.estado = el.dataset.estado = e.tipo;
      if (el.textContent !== e.texto) el.textContent = e.texto;
      b.title = [vivo.epiteto(id), e.texto].filter(Boolean).join(": ");
    });
    const cv = cena.querySelector("canvas");
    V.ags = [...cena.querySelectorAll(".cons-ag")].map((b) => ({ id: b.dataset.id, estado: b.dataset.estado, n: vivo.tarefas(b.dataset.id, catDe(b.dataset.id)) }));
    if (V.canvas !== cv) { V.canvas = cv; V.p = window.Palco.particulas(170); V.cena = window.Palco.cena({ nome: "Olimpo", canvas: cv, quadro }); }
    V.cena.acorda();
    const f = ((vivo.panteao() || {}).feed_autonomo || [])[0], ult = document.getElementById("consUltimo");
    ult.textContent = f ? `Última ação: ${(FIGURAS[f.agente] || [f.agente])[0]}, há ${ago(f.atualizado_em)}. ${f.acao_tomada || f.detalhe || ""}` : vivo.panteao() ? "Última ação dos guardiões: sem dados ainda." : "";
    const v = document.querySelector(".conselho-faixa video");
    if (document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches) v.pause(); else if (v.paused) v.play().catch(() => {});
  }
  document.addEventListener("visibilitychange", () => { const v = document.querySelector(".conselho-faixa video"); if (v && document.hidden) v.pause(); });
})();
