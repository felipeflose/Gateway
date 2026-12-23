// A marca viva de cada agente em volta do medalhão, na cor dele. Quem manda é o estado real:
// vigiando move devagar, trabalhando acelera e acende, alerta fica vermelho, na fila orbita, pausado ou sem dados não se move.
(function () {
  "use strict";
  const { luz, aura, fogo, corDe, parado } = window.Palco, TAU = Math.PI * 2;
  const FORCA = { ocioso: 0.12, vigiando: 0.45, fila: 0.55, questionando: 0.85, trabalhando: 1, alerta: 0.8, pausado: 0, vazio: 0 };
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
  /** Quem não tem marca própria (agente novo): dois arcos que giram. */
  const COMUM = ({ c, x, y, r, t, f, cor }) => [0, Math.PI].forEach((a) => arco(c, x, y, r + 7, t + a, t + a + 1.2, cor, 2.6, 0.45 + f * 0.5));

  /** Desenha só do lado de fora do círculo: a luz nunca cobre o rosto. */
  window.foraDoRosto = (c, x, y, r, fn) => { c.save(); c.beginPath(); c.rect(x - r * 5, y - r * 5, r * 10, r * 10); c.arc(x, y, r, 0, TAU, true); c.clip("evenodd"); fn(); c.restore(); };
  /** Desenha o estado de um agente. `oco`: o canvas está por cima do rosto, então recorta. `n`: quantas tarefas dele estão na fila (viram luas em órbita). */
  window.marcaDoAgente = function (c, o) {
    if (o.oco) return window.foraDoRosto(c, o.x, o.y, o.r, () => window.marcaDoAgente(c, { ...o, oco: false }));
    const { id, x, y, r, t, estado, n = 0 } = o;
    const f = FORCA[estado] ?? 0, cor = corDe(id);
    if (!f && !n) return;
    c.lineCap = "round"; c.lineJoin = "round";
    if (estado === "alerta") {      // o perigo pulsa por cima da marca
      const p = parado() ? 0.5 : (t * 0.9) % 1; aura(c, x, y, r * (1.5 + Math.sin(t * 5) * 0.12), "#e02a2a", 0.75);
      arco(c, x, y, r + 2 + p * r * 0.6, 0, TAU, "#d11f1f", 3.5 * (1 - p) + 0.5, 1 - p);
    } else if (estado === "trabalhando") {      // aura viva: respira forte e solta brasas da cor dele
      aura(c, x, y, r * (1.75 + Math.sin(t * 3) * 0.16), cor, 0.85);
      for (let i = 0; i < 14; i++) { const k = (t * 0.55 + i * 0.618) % 1, a = i * 2.399 + t * 0.6; luz(c, x + Math.cos(a) * (r + 2 + k * 8), y + Math.sin(a) * (r + 2) - k * r * 0.9, 4.5 * (1 - k) + 1, cor, Math.sin(k * Math.PI)); }
    } else if (estado === "questionando") { const p = (t * 0.7) % 1; arco(c, x, y, r + 3 + p * r * 0.55, 0, TAU, cor, 3, 1 - p); }
    else if (estado === "ocioso") aura(c, x, y, r * (1.22 + Math.sin(t * 0.9 + x) * 0.05), cor, 0.18);
    else if (estado === "vigiando") { const p = (t * 0.45 + x * 0.003) % 1; aura(c, x, y, r * 1.3, cor, 0.3); arco(c, x, y, r + 2 + p * r * 0.5, 0, TAU, cor, 2.6 * (1 - p) + 0.4, 0.9 * (1 - p)); }      // anel que pulsa
    else aura(c, x, y, r * (1.32 + Math.sin(t * 1.2 + x) * 0.07), cor, 0.35);
    if (f) (MARCA[id] || COMUM)({ c, x, y, r, t: t * (0.45 + f * 0.9) + x * 0.01, f, cor });
    if (n) {      // órbita visível: uma lua por tarefa, até 8
      const R = r + 24; c.setLineDash([3, 5]); arco(c, x, y, R, 0, TAU, cor, 1.5, 0.75); c.setLineDash([]);
      for (let i = 0; i < Math.min(8, n); i++) { const [px, py] = em(x, y, R, t * 0.9 + (i * TAU) / Math.min(8, n)); luz(c, px, py, 8, cor, 1); c.globalAlpha = 1; c.fillStyle = cor; c.beginPath(); c.arc(px, py, 3.4, 0, TAU); c.fill(); }
    }
    c.globalAlpha = 1;
  };
  window.MARCAS = Object.keys(MARCA);
})();
