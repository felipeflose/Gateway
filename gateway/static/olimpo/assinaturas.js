// A régua do estado: o instrumento de cada agente, na cor dele, e a luz de cada estado. Quem manda é o estado real.
(function () {
  "use strict";
  const { luz, aura, fogo, corDe } = window.Palco, TAU = Math.PI * 2, SONO_S = 300;
  const arco = (c, x, y, r, a, b, cor, l, al) => { c.globalAlpha = al; c.strokeStyle = cor; c.lineWidth = l; c.beginPath(); c.arc(x, y, r, a, b); c.stroke(); };
  const traco = (c, pts, cor, l, al) => { c.globalAlpha = al; c.strokeStyle = cor; c.lineWidth = l; c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.stroke(); };
  const em = (x, y, r, a) => [x + Math.cos(a) * r, y + Math.sin(a) * r];

  // o: contexto { c, x, y, r (borda do medalhão), t (tempo já no ritmo do estado), f (força 0..1), cor }
  const MARCA = {
    // Cérbero: três brasas, uma por cabeça, com faísca
    cerbero: ({ c, x, y, r, t, f, cor }) => [0, 1, 2].forEach((i) => { const [px, py] = em(x, y, r + 6, -Math.PI / 2 + (i - 1) * 0.75 + Math.sin(t + i) * 0.08); fogo(c, px, py, r * 0.16, r * (0.3 + f * 0.4), "#ffb347", cor, t * 1.3, 6, i * 0.3); }),
    // Odisseu: rosa dos ventos girando para o rumo
    odisseu: ({ c, x, y, r, t, f, cor }) => { const g = t * 0.4 + Math.sin(t * 0.9) * 0.5; for (let i = 0; i < 8; i++) { const a = g + (i * TAU) / 8; traco(c, [em(x, y, r + 4, a), em(x, y, r + (i % 2 ? 9 : 16), a)], cor, i % 2 ? 1.6 : 3, 0.45 + f * 0.5); } },
    // Atlas: anéis da esfera celeste
    atlas: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 3; i++) { c.globalAlpha = 0.35 + f * 0.5; c.strokeStyle = cor; c.lineWidth = 2; c.beginPath(); c.ellipse(x, y, r + 11, (r + 11) * Math.abs(Math.cos(t * 0.6 + i * 1.05)), i * 1.05, 0, TAU); c.stroke(); } const [px, py] = em(x, y, r + 11, t); luz(c, px, py, 7, "#ffe2a0", 0.5 + f * 0.5); },
    // Héstia: coroa de fogo
    hestia: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 9; i++) { const [px, py] = em(x, y, r + 3, -Math.PI + (i * Math.PI) / 8); fogo(c, px, py, r * 0.15, r * (0.28 + f * 0.5), "#ffd27a", cor, t, 4, i * 0.17); } },
    // Égide: relâmpagos na borda do escudo
    egide: ({ c, x, y, r, t, f, cor }) => { const b = Math.floor(t * 5); for (let i = 0; i < 3; i++) { const s = Math.sin(b * 12.9 + i * 78.2) * 43758.5, a0 = (s - Math.floor(s)) * TAU; if ((b + i) % 3 && f < 0.9) continue; const p = []; for (let k = 0; k < 7; k++) p.push(em(x, y, r + 5 + (k % 2 ? 8 : 0) + Math.sin(b + k * 5) * 3, a0 + k * 0.13)); traco(c, p, cor, 4, 0.35); traco(c, p, "#f5ecff", 1.6, 0.95); } arco(c, x, y, r + 5, 0, TAU, cor, 1.5, 0.35); },
    // Hermes: as duas serpentes do caduceu
    hermes: ({ c, x, y, r, t, f, cor }) => { for (let k = 0; k < 2; k++) for (let i = 0; i < 16; i++) { const a = t * 1.3 + i * 0.11, d = r + 8 + Math.sin(i * 0.8 + t * 5 + k * Math.PI) * 5; const [px, py] = em(x, y, d, a + k * Math.PI); luz(c, px, py, 1.5 + i * 0.25, k ? "#ffe6a8" : cor, (i / 16) * (0.5 + f * 0.5)); } },
    // Prometeu: a tocha que dá a volta
    prometeu: ({ c, x, y, r, t, f, cor }) => { const a = -Math.PI / 2 + Math.sin(t * 0.7) * 1.1, [px, py] = em(x, y, r + 7, a); fogo(c, px, py, r * 0.24, r * (0.55 + f * 0.6), "#ffd98a", cor, t * 1.2, 12); luz(c, px, py, r * 0.3, "#ff8a3c", 0.7); },
    // Argos: olhos que abrem e piscam em volta
    argos: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 9; i++) { const [px, py] = em(x, y, r + 10, (i * TAU) / 9 + t * 0.12), ab = Math.max(0.08, Math.min(1, 1.6 * Math.abs(Math.sin(t * 0.7 + i * 2.4)))); c.globalAlpha = 0.55 + f * 0.45; c.fillStyle = "#fffdf4"; c.strokeStyle = cor; c.lineWidth = 1.6; c.beginPath(); c.ellipse(px, py, 6, 3.8 * ab, 0, 0, TAU); c.fill(); c.stroke(); if (ab > 0.4) { c.fillStyle = cor; c.beginPath(); c.arc(px + Math.sin(t * 1.4) * 2, py, 2.2, 0, TAU); c.fill(); } } },
    // Mnemosine: fios da memória que se escrevem
    mnemosine: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 4; i++) { const a = (t * 0.5 + i * 1.6) % TAU, l = 1.1 + Math.sin(t + i) * 0.4; arco(c, x, y, r + 5 + i * 3.4, a, a + l, cor, 2, 0.35 + f * 0.5); const [px, py] = em(x, y, r + 5 + i * 3.4, a + l); luz(c, px, py, 5, cor, 0.9); } },
    // Caronte: as duas moedas, lado a lado, que acendem uma depois da outra
    caronte: ({ c, x, y, r, t, f, cor }) => [-1, 1].forEach((k, i) => { const vez = (Math.sin(t * 1.6 - i * 1.6) + 1) / 2; arco(c, x + k * (r + 6), y + r + 8, 5, 0, Math.PI * 2, cor, 3, 0.25 + vez * (0.4 + f * 0.35)); }),
    // Jano: dois arcos de porta, um de cada lado, que se acendem em vez
    jano: ({ c, x, y, r, t, f, cor }) => [0, 1].forEach((k) => { const g = k ? 0 : Math.PI, vez = (Math.sin(t * 1.4 + k * Math.PI) + 1) / 2; arco(c, x, y, r + 9, g - 0.9, g + 0.9, cor, 3, 0.25 + vez * (0.4 + f * 0.35)); const [px, py] = em(x, y, r + 9, g); luz(c, px, py, 7, "#f4c542", vez); }),
    // Nêmesis: os pratos da balança
    nemesis: ({ c, x, y, r, t, f, cor }) => { const g = Math.sin(t * 1.1) * 0.22, A = em(x, y, r + 9, Math.PI + g), B = em(x, y, r + 9, g); arco(c, x, y, r + 9, Math.PI + g, TAU + g, cor, 2, 0.4 + f * 0.4); [A, B].forEach(([px, py]) => { traco(c, [[px - 6, py + 11], [px, py], [px + 6, py + 11]], cor, 1.6, 0.8); c.globalAlpha = 0.9; c.fillStyle = cor; c.beginPath(); c.arc(px, py + 11, 7, 0, Math.PI); c.fill(); }); },
    // Arquimedes: polígonos que giram um dentro do outro
    arquimedes: ({ c, x, y, r, t, f, cor }) => [3, 6].forEach((n, k) => traco(c, Array.from({ length: n + 1 }, (_, i) => em(x, y, r + (k ? 9 : 18), (k ? -1 : 1) * t * 0.5 + (i * TAU) / n)), cor, 1.8, 0.35 + f * 0.5)),
    // Deméter: sementes de ouro que caem
    demeter: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 12; i++) { const k = (t * 0.28 + i * 0.618) % 1, lado = i % 2 ? 1 : -1, px = x + lado * (r + 4 + Math.sin(t * 2 + i) * 5), py = y - r + k * r * 2.1; luz(c, px, py, 4.5, i % 3 ? "#e8c04a" : cor, Math.sin(k * Math.PI) * (0.5 + f * 0.5)); } },
    // Sócrates: a lanterna que procura
    socrates: ({ c, x, y, r, t, f, cor }) => { const a = t * 0.8, [px, py] = em(x, y, r + 9, a); c.globalAlpha = 0.16 + f * 0.2; c.fillStyle = "#ffcf6b"; c.beginPath(); c.moveTo(px, py); c.arc(px, py, r * 0.95, a - 0.45, a + 0.45); c.fill(); luz(c, px, py, 11, "#ffcf6b", 0.95); arco(c, x, y, r + 9, a - 1.4, a, cor, 2, 0.5); },
    // Orfeu: a corda da lira vibrando
    falador: ({ c, x, y, r, t, f, cor }) => { for (let k = 0; k < 3; k++) { const p = []; for (let i = 0; i <= 40; i++) p.push(em(x, y, r + 7 + k * 4 + Math.sin(i * 0.94 + t * (5 + k)) * (1.5 + f * 3), (i * TAU) / 40)); traco(c, p, cor, 1.6, 0.6 - k * 0.15); } },
    // Perseu: a varredura do escudo espelhado
    investigador: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 14; i++) arco(c, x, y, r + 9, t * 1.4 - i * 0.08 - 0.09, t * 1.4 - i * 0.08, cor, 9, (1 - i / 14) * (0.35 + f * 0.45)); const [px, py] = em(x, y, r + 9, t * 1.4); luz(c, px, py, 7, "#fff3d0", 1); },
    // Pégaso: asas que batem
    pilulas: ({ c, x, y, r, t, f, cor }) => [-1, 1].forEach((d) => { for (let i = 0; i < 4; i++) { const a = (d < 0 ? Math.PI : 0) - d * (0.15 + i * 0.22 + Math.sin(t * 3) * 0.16); traco(c, [em(x, y, r + 4, a), em(x, y, r + 20 - i * 3, a - d * 0.16)], cor, 4 - i * 0.6, 0.45 + f * 0.45); } }),
    // Dédalo: as paredes do labirinto giram e se alinham
    "obsidian-graph": ({ c, x, y, r, t, f, cor }) => [0, 1, 2].forEach((k) => { const g = t * (0.5 - k * 0.42); for (let i = 0; i < 3; i++) arco(c, x, y, r + 5 + k * 5, g + i * 2.1, g + i * 2.1 + 1.45 - k * 0.2, cor, 2.4, 0.4 + f * 0.5); }),
    // Quíron: a flecha que parte do arco
    gateway: ({ c, x, y, r, t, f, cor }) => { arco(c, x, y, r + 8, -0.9, 0.9, cor, 2.6, 0.55 + f * 0.4); const k = (t * 0.55) % 1, d = r + 4 + k * 22; traco(c, [[x + d - 12, y], [x + d, y]], "#b8862f", 2.4, 1 - k); luz(c, x + d, y, 6, cor, 1 - k); },
    // Talos: engrenagem de bronze
    "mac-mini": ({ c, x, y, r, t, f, cor }) => { arco(c, x, y, r + 6, 0, TAU, cor, 2.4, 0.4 + f * 0.4); for (let i = 0; i < 14; i++) { const a = t * 0.45 + (i * TAU) / 14; traco(c, [em(x, y, r + 6, a), em(x, y, r + 13, a)], cor, 5, 0.4 + f * 0.5); } },
    // Íris: o arco de sete cores
    iris: ({ c, x, y, r, t, f }) => ["#e24b4b", "#ef9b3a", "#e6cf45", "#4cae6a", "#3f8fd6", "#7a5bd0"].forEach((k, i) => arco(c, x, y, r + 4 + i * 2.6, Math.PI + Math.sin(t * 0.8 + i * 0.2) * 0.35, TAU + Math.sin(t * 0.8 + i * 0.2) * 0.35, k, 2.4, 0.55 + f * 0.45)),
    // Olimpo: raios de ouro
    olimpo: ({ c, x, y, r, t, f, cor }) => { for (let i = 0; i < 12; i++) { const a = t * 0.18 + (i * TAU) / 12; traco(c, [em(x, y, r + 4, a), em(x, y, r + 9 + 6 * Math.abs(Math.sin(t * 1.4 + i)), a)], cor, 2.4, 0.5 + f * 0.4); } },
  };
  /** Desenha só do lado de fora do círculo: a luz nunca cobre o rosto. */
  window.foraDoRosto = (c, x, y, r, fn) => { c.save(); c.beginPath(); c.rect(x - r * 5, y - r * 5, r * 10, r * 10); c.arc(x, y, r, 0, TAU, true); c.clip("evenodd"); fn(); c.restore(); };
  window.MARCAS = Object.keys(MARCA);

  // ---- a régua do estado, uma só para Ômega, Olimpo, Semideuses, Panteão e Apps: quem lê uma tela lê todas.
  // trabalhando: aura e anel que gira; na IA: feixe; vigiando: cone que varre; na fila: luas; erro: vermelho que bate (o tremor é do CSS).
  /** Usando a IA: feixe com luzes correndo a 120 px/s do primeiro ponto ao segundo. */
  window.feixeDeLuz = function (c, x0, y0, x1, y1, cor, t, fase = 0, e = 1) {
    const d = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (x1 - x0) / d, uy = (y1 - y0) / d, vibra = 0.5 + 0.5 * Math.sin(TAU * (t + fase)); c.lineCap = "round";
    for (const [w, k, al] of [[20 + 5 * vibra, cor, 0.2], [9, cor, 0.5], [2.6, "#fffdf4", 0.95]]) { c.globalAlpha = al; c.strokeStyle = k; c.lineWidth = w * e; c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke(); }
    for (let s = (t * 120) % (30 * e); s < d; s += 30 * e) luz(c, x0 + ux * s, y0 + uy * s, 9 * e, cor, 1);
    luz(c, x1, y1, (24 + 6 * vibra) * e, cor, 0.9);
  };
  /** O corpo de cada estado em volta de um rosto. `e` é a escala; `t` em segundos; `fase`, a fração de ciclo do agente; `n`, tarefas na fila; `marca`, o instrumento dele. */
  window.sinalDoEstado = function (c, { id, x, y, r, estado, t, fase = 0, e = 1, n = 0, desde = Infinity, marca = false }) {
    const k = corDe(id), ciclo = (hz) => t * hz + fase, onda = (hz) => 0.5 - 0.5 * Math.cos(TAU * ciclo(hz)); c.lineCap = "round";
    if (estado === "trabalhando" || estado === "questionando") {
      const p = onda(1); aura(c, x, y, r * 1.75 + 12 * e * p, k, 0.95); arco(c, x, y, r + (8 + 12 * p) * e, 0, TAU, k, 2 * e, 0.75 - 0.5 * p);
      if (marca) { MARCA[id] ? MARCA[id]({ c, x, y, r: r + 13 * e, t: t * 1.3, f: 1, cor: k }) : 0; c.lineCap = "round"; }
      arco(c, x, y, r + 7 * e, 0, TAU, "#fffdf4", 5 * e, 0.9); const g = TAU * ciclo(0.55); arco(c, x, y, r + 7 * e, g, g + 1.9, k, 5 * e, 1); arco(c, x, y, r + 7 * e, g + Math.PI, g + Math.PI + 0.7, k, 5 * e, 0.6);
    } else if (estado === "vigiando") {
      const R = (r + 6 * e) * (1 + 0.06 * onda(0.4)), g = TAU * ciclo(0.07); c.fillStyle = k;
      for (const [w, l, al] of [[0.42, 30, 0.2], [0.26, 34, 0.26]]) { c.globalAlpha = al; c.beginPath(); c.moveTo(x, y); c.arc(x, y, r + l * e, g - w, g + w); c.fill(); }
      arco(c, x, y, R, 0, TAU, k, 2.4 * e, 0.8); luz(c, x + Math.cos(g) * (r + 30 * e), y + Math.sin(g) * (r + 30 * e), 6 * e, k, 0.9);
    } else if (estado === "fila") arco(c, x, y, r + 6 * e, 0, TAU, k, 1.6 * e, 0.35 + 0.3 * onda(0.3));
    else if (estado === "alerta") { arco(c, x, y, r + 6 * e, 0, TAU, "#d11f1f", 3 * e, 0.9); if (marca) { const p = ciclo(0.9) % 1; aura(c, x, y, r * (1.6 + 0.12 * Math.sin(t * 5)), "#e02a2a", 0.7); arco(c, x, y, r + (6 + 26 * p) * e, 0, TAU, "#d11f1f", (6 * (1 - p) + 0.5) * e, 1 - p); } }
    else if (estado === "ocioso" && Date.now() / 1000 - desde > SONO_S) for (let i = 0; i < 3; i++) { const f = (ciclo(0.16) + i / 3) % 1; c.globalAlpha = 0.6 * Math.sin(f * Math.PI); c.fillStyle = "#5C5040"; c.font = `700 ${((9 + 6 * f) * e).toFixed(1)}px Cinzel, serif`; c.fillText("z", x + r * 0.8 + (f * 14 + Math.sin(f * 6) * 3) * e, y - r * 0.8 - f * 22 * e); }
    if (n) { const R = r + 17 * e, l = Math.min(8, n); c.setLineDash([4, 7]); arco(c, x, y, R, 0, TAU, k, 1.4 * e, 0.8); c.setLineDash([]);
      for (let i = 0; i < l; i++) { const [px, py] = em(x, y, R, t * 0.9 + (i * TAU) / l); luz(c, px, py, 13 * e, k, 1); c.globalAlpha = 1; c.fillStyle = k; c.strokeStyle = "#fffdf4"; c.lineWidth = 1.4; c.beginPath(); c.arc(px, py, 4 * e, 0, TAU); c.fill(); c.stroke(); } }
    c.globalAlpha = 1;
  };
  let borracha = null;
  /** Tira a luz de cima de um rosto, com borda macia. Vale para o que já foi desenhado no canvas. */
  window.livraRosto = function (c, x, y, rx, ry = rx) {
    if (!borracha) { borracha = document.createElement("canvas"); borracha.width = borracha.height = 64; const b = borracha.getContext("2d"), g = b.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, "#000"); g.addColorStop(0.8, "#000"); g.addColorStop(1, "transparent"); b.fillStyle = g; b.fillRect(0, 0, 64, 64); }
    c.globalCompositeOperation = "destination-out"; c.globalAlpha = 1; c.drawImage(borracha, x - rx, y - ry, rx * 2, ry * 2); c.globalCompositeOperation = "source-over";
  };
  /** Onde está o rosto na imagem de cena de cada agente, em fração da largura (x, raio) e da altura (y). */
  const NA_CENA = { argos: [0.735, 0.19, 0.06], arquimedes: [0.754, 0.25, 0.066], atlas: [0.67, 0.49, 0.054], cerbero: [0.645, 0.375, 0.115], demeter: [0.673, 0.29, 0.054], egide: [0.708, 0.477, 0.1], falador: [0.671, 0.3, 0.045], gateway: [0.631, 0.285, 0.043], hermes: [0.773, 0.19, 0.042], hestia: [0.767, 0.21, 0.045], jano: [0.66, 0.389, 0.056], caronte: [0.664, 0.412, 0.08], investigador: [0.717, 0.165, 0.046], "mac-mini": [0.735, 0.11, 0.042], mnemosine: [0.704, 0.245, 0.058], nemesis: [0.772, 0.178, 0.044], "obsidian-graph": [0.756, 0.38, 0.05], odisseu: [0.742, 0.21, 0.063], pilulas: [0.66, 0.235, 0.048], prometeu: [0.795, 0.275, 0.064], socrates: [0.744, 0.23, 0.043] };
  /** O rosto dentro de uma caixa que mostra a cena com object-fit: cover. */
  window.rostoNoNicho = function (id, img, l, a) {
    const f = NA_CENA[id]; if (!f) return { x: l / 2, y: a * 0.35, r: l * 0.16 }; if (id === "egide") return { x: l / 2, y: a * 0.58, r: l * 0.42 };      // o nicho dela mostra só o escudo, ampliado
    const s = Math.max(l / 1280, a / 720), px = (parseFloat(getComputedStyle(img).objectPosition) || 50) / 100; return { x: (l - 1280 * s) * px + f[0] * 1280 * s, y: (a - 720 * s) / 2 + f[1] * 720 * s, r: f[2] * 1280 * s };
  };
  /** Contorno de um nicho em arco: o ponto a `s` pixels da base esquerda. */
  function noArco({ x, y, l, a, R }, s) {
    const reto = a - R, quarto = (R * Math.PI) / 2, topo = l - 2 * R;
    if (s < reto) return [x, y + a - s]; s -= reto; if (s < quarto) { const g = Math.PI + s / R; return [x + R + Math.cos(g) * R, y + R + Math.sin(g) * R]; } s -= quarto;
    if (s < topo) return [x + R + s, y]; s -= topo; if (s < quarto) { const g = -Math.PI / 2 + s / R; return [x + l - R + Math.cos(g) * R, y + R + Math.sin(g) * R]; } return [x + l, y + R + s - quarto];
  }
  /** O nicho inteiro responde ao estado: luz em volta do rosto, feixe de cima a baixo na IA e luzes que correm pela moldura. `k`: { x, y, l, a, R, rosto, fim } */
  window.nichoVivo = function (c, k, { id, estado, ia, t, fase, n, desde }) {
    if (!estado || estado === "vazio" || estado === "pausado") return;
    const cor = corDe(id), e = Math.max(1, Math.min(2, k.rosto.r / 22)), fx = k.x + k.rosto.x, fy = k.y + k.rosto.y, ago = estado === "trabalhando" || estado === "questionando", contorno = () => { c.beginPath(); c.moveTo(k.x, k.y + k.a); c.lineTo(k.x, k.y + k.R); c.arcTo(k.x, k.y, k.x + k.R, k.y, k.R); c.lineTo(k.x + k.l - k.R, k.y); c.arcTo(k.x + k.l, k.y, k.x + k.l, k.y + k.R, k.R); c.lineTo(k.x + k.l, k.y + k.a); };
    c.save(); contorno(); c.clip();
    if (ia) window.feixeDeLuz(c, fx, k.y + k.a * (k.fim || 1), fx, k.y, cor, t, fase, e * 1.5);
    window.sinalDoEstado(c, { id, estado, t, fase, e, n, desde, marca: true, x: fx, y: fy, r: k.rosto.r }); c.restore(); window.livraRosto(c, fx, fy, k.rosto.r * 1.12);
    const total = 2 * (k.a - k.R) + Math.PI * k.R + k.l - 2 * k.R, corre = (voltas, cauda, r, tom, q) => { for (let j = 0; j < q; j++) for (let i = cauda; i >= 0; i--) { const s = (((t * voltas + fase + j / q) % 1) * total) - i * r * 0.55; if (s < 0) continue; const [px, py] = noArco(k, s); luz(c, px, py, r * (1 - i / (cauda + 3)), tom, 1 - i / (cauda + 1)); } }, bate = 0.5 + 0.5 * Math.sin(TAU * (t * (estado === "alerta" ? 1.4 : 1) + fase));
    if (ago) { c.globalAlpha = 0.35 + 0.5 * bate; c.strokeStyle = cor; c.lineWidth = 5; contorno(); c.stroke(); corre(0.3, 14, 15, cor, 2); }
    else if (estado === "vigiando") corre(0.09, 9, 9, cor, 1);
    else if (estado === "fila") { c.globalAlpha = 0.9; c.strokeStyle = cor; c.lineWidth = 4; c.setLineDash([4, 14]); c.lineDashOffset = -t * 22; contorno(); c.stroke(); c.setLineDash([]); }
    else if (estado === "alerta") { c.globalAlpha = 0.45 + 0.55 * bate; c.strokeStyle = "#e0241c"; c.lineWidth = 3 + 5 * bate; contorno(); c.stroke(); }
    c.globalAlpha = 1;
  };
})();
