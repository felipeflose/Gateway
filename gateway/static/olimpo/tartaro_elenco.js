// Elenco do Tártaro: 15 bonecos articulados. Cada peça (cabeça, tronco, braço, perna, arma) é pintada uma vez e
// montada a cada quadro sobre um esqueleto com cinemática inversa: é o que deixa o vilão andar, pular, escalar e puxar.
// Unidade: a altura do vilão vale 1; pés em (0,0), y para baixo, olhando para a direita.
(function () {
  "use strict";
  const T = Math.PI * 2, LAVA = "#ff8a2c", TRACO = "#140508";
  const tom = (h, k) => { const n = parseInt(h.slice(1), 16), m = (v) => Math.round(k > 0 ? v + (255 - v) * k : v * (1 + k)); return `rgb(${m(n >> 16)},${m((n >> 8) & 255)},${m(n & 255)})`; };
  // g = corpulência; saia = comprimento do pano; arma e extras são funções desenhadas abaixo
  const FICHAS = {
    timeout: { pele: "#b07a54", pano: "#6b4326", cabelo: "#33231b", g: 1.18, barba: 0.1, pedra: 1 },
    ram_oom: { pele: "#7d3b34", pano: "#3a1512", cabelo: "#ff7a1e", g: 1.3, chifres: 2, asas: "#5a1c1a", chamas: 1, garras: 1 },
    ssd_disco: { pele: "#a8906f", pano: "#3d3550", cabelo: "#d9d3c4", g: 1.05, barba: 0.22, coroa: 1, saia: 0.33, tunica: 1, arma: "foice" },
    loop_repeticao: { pele: "#a9674a", pano: "#4a2c22", cabelo: "#241815", g: 1, barba: 0.05, roda: 1 },
    download_modelo: { pele: "#7f98a0", pano: "#4b5a50", cabelo: "#5a6a6c", g: 0.72, barba: 0.14, arma: "tigela", costelas: 1 },
    modelo_incompativel_400: { pele: "#b88660", pano: "#8c2323", cabelo: "#2a1c16", g: 1.08, elmo: 1, armadura: 1, arma: "escudo" },
    auth_permissao: { pele: "#5f8a5a", pano: "#2f4a3a", cabelo: "#3f7a3c", g: 0.92, asas: "#2f5038", cobras: 1, cauda: "ferrao", saia: 0.2, tunica: 1, arma: "chicote" },
    escalonamento_bloqueado: { pele: "#9a7350", pano: "#54452c", cabelo: "#4a3018", g: 1.36, cabecas: 2, arma: "clava", barba: 0.04 },
    contexto_estouro: { pele: "#8fa9b8", pano: "#3d6a86", cabelo: "#22384a", g: 1.05, longo: 1, saia: 0.38, tunica: 1, arma: "jarro" },
    json_invalido: { pele: "#b5803c", pano: "#5a3416", cabelo: "#7a3d14", g: 1.24, juba: 1, chifres: 1, focinho: 1, cauda: "cobra", garras: 1 },
    git_worktree: { pele: "#3f8a72", pano: "#1f4a40", cabelo: "#2f6a58", g: 1.28, cabecas: 5, cauda: "lisa", garras: 1, escamas: 1 },
    codigo_teste: { pele: "#a06a78", pano: "#4a1830", cabelo: "#b0202c", g: 0.8, asas: "#4a1428", cobras: 1, saia: 0.3, tunica: 1, arma: "tocha" },
    rede_http: { pele: "#b9b39c", pano: "#26303a", cabelo: "#26303a", g: 0.86, capuz: 1, caveira: 1, saia: 0.39, tunica: 1, arma: "remo" },
    gateway_reinicio: { pele: "#a87c62", pano: "#5b4a30", cabelo: "#4a3a2c", g: 1.26, barba: 0.07, abutre: 1, ferida: 1 },
    desconhecido: { pele: "#241c3c", pano: "#1c1636", cabelo: "#1c1636", g: 0.95, capuz: 1, saia: 0.4, tunica: 1, estrelas: 1, olhos: "#c9b6ff" },
  };

  const HEROI = { pele: "#d9a06c", pano: "#c98f36", cabelo: "#5a3216", g: 1.34, barba: 0.045, heroi: 1, arma: "luz", olhos: "#d8f0ff" };

  // ---- pintura das peças: base, luz fria em cima, lava embaixo e contorno grosso
  function pinta(c, p, base, traco = 0.013, luz = 1) {
    c.save(); c.fillStyle = base; c.fill(p); c.clip(p); c.lineJoin = "round";
    c.save(); c.translate(0.016, 0.02); c.globalAlpha = 0.5 * luz; c.strokeStyle = base[0] === "#" ? tom(base, 0.42) : base; c.lineWidth = 0.04; c.stroke(p); c.restore();
    c.save(); c.translate(-0.022, -0.026); c.globalAlpha = 0.42; c.strokeStyle = "#1a0406"; c.lineWidth = 0.075; c.stroke(p); c.restore();
    c.save(); c.translate(-0.007, -0.01); c.globalAlpha = 0.9 * luz; c.strokeStyle = LAVA; c.lineWidth = 0.022; c.stroke(p); c.restore();
    c.restore(); c.strokeStyle = TRACO; c.lineWidth = traco; c.lineJoin = "round"; c.stroke(p);
  }
  const P = (d) => new Path2D(d);
  const risco = (c, d, cor, w) => { c.strokeStyle = cor; c.lineWidth = w; c.lineCap = "round"; c.stroke(P(d)); };
  const bola = (x, y, r, r2 = r) => { const p = new Path2D(); p.ellipse(x, y, r, r2, 0, 0, T); return p; };
  /** Membro do quadril/ombro (0,0) até (0,l), com o volume do músculo. */
  const membro = (r1, r2, l, m = 1.18) => P(`M${-r1},0 C${-r1 * m},${l * 0.4} ${-r2 * 1.1},${l * 0.75} ${-r2},${l} A${r2},${r2} 0 0 0 ${r2},${l} C${r2 * 1.1},${l * 0.75} ${r1 * m},${l * 0.4} ${r1},0 A${r1},${r1} 0 0 0 ${-r1},0Z`);
  function peca(k, x0, y0, x1, y1, f) {
    const im = document.createElement("canvas"); im.width = Math.ceil((x1 - x0) * k); im.height = Math.ceil((y1 - y0) * k);
    const c = im.getContext("2d"); c.scale(k, k); c.translate(-x0, -y0); f(c); const o = { im, x: x0, y: y0, w: im.width / k, h: im.height / k };
    if (window.createImageBitmap) createImageBitmap(im).then((b) => { o.im = b; }, () => {});      // imagem fixa sai muito mais barata que canvas
    return o;
  }
  const pecaCrua = peca;
  const algema = (c, y, r) => { pinta(c, P(`M${-r},${y - 0.018} L${r},${y - 0.018} L${r * 1.05},${y + 0.018} L${-r * 1.05},${y + 0.018}Z`), "#8a7048", 0.01); };

  function olho(c, x, y, r, cor) { c.save(); c.shadowColor = "#ff5a10"; c.shadowBlur = 14; c.fillStyle = cor; c.beginPath(); c.moveTo(x - r * 1.5, y - r * 0.9); c.quadraticCurveTo(x + r * 0.4, y - r * 0.6, x + r * 1.5, y + r * 0.25); c.quadraticCurveTo(x, y + r * 1.3, x - r * 1.5, y - r * 0.9); c.fill(); c.fill(); c.shadowBlur = 0; c.fillStyle = "#fff6d0"; c.beginPath(); c.arc(x + r * 0.25, y + r * 0.1, r * 0.38, 0, T); c.fill(); c.restore(); }
  function boca(c, x, y, l, a) { c.fillStyle = "#2a0408"; c.fill(P(`M${x - l},${y} Q${x},${y - a * 0.5} ${x + l},${y - a * 0.3} Q${x + l * 0.6},${y + a} ${x},${y + a} Q${x - l * 0.8},${y + a * 0.9} ${x - l},${y}Z`)); c.fillStyle = "#f4e6c4"; for (let i = 0; i < 4; i++) { const u = x - l * 0.75 + i * l * 0.46; c.fill(P(`M${u},${y - a * 0.18} l${l * 0.36},0 l${-l * 0.18},${a * 0.5}Z`)); } }
  function chifre(c, x, y, f, k, cor = "#d8c49a") { pinta(c, P(`M${x - 0.028 * k},${y} C${x - 0.03 * f * k},${y - 0.09 * k} ${x + 0.06 * f * k},${y - 0.12 * k} ${x + 0.1 * f * k},${y - 0.2 * k} C${x + 0.1 * f * k},${y - 0.1 * k} ${x + 0.06 * k},${y - 0.05 * k} ${x + 0.03 * k},${y + 0.01}Z`), cor, 0.01); }

  function cabeca(c, F) {
    const morde = F.heroi ? (k, x, y, l) => risco(k, `M${x - l * 0.7},${y + 0.004} L${x + l * 0.8},${y - 0.004}`, "#3a120c", 0.014) : boca;
    const cab = F.cabelo, olhos = F.olhos || "#ffc233";
    if (F.capuz) {
      pinta(c, P("M-.17,.05 C-.2,-.14 -.12,-.33 .02,-.32 C.12,-.31 .17,-.2 .15,-.1 C.15,-.03 .12,.03 .08,.07Z"), F.pano);
      c.fillStyle = "#08040a"; c.fill(P("M-.035,-.02 C-.07,-.14 -.02,-.25 .05,-.25 C.12,-.24 .145,-.16 .13,-.08 C.12,-.01 .06,.03 .02,.03Z"));
      if (F.caveira) { pinta(c, P("M-.02,-.13 C-.02,-.22 .12,-.23 .125,-.13 C.125,-.09 .11,-.08 .105,-.06 L.1,-.015 L.03,-.01 L.02,-.06 C-.005,-.08 -.02,-.1 -.02,-.13Z"), F.pele, 0.009); c.fillStyle = "#12060a"; c.fill(bola(0.035, -0.125, 0.026, 0.024)); c.fill(bola(0.097, -0.12, 0.02, 0.022)); c.fill(P("M.068,-.095 l.014,.025 l-.024,0Z")); risco(c, "M.035,-.04 L.098,-.042 M.05,-.052 L.05,-.026 M.066,-.052 L.066,-.026 M.082,-.052 L.082,-.026", "#12060a", 0.006); }
      olho(c, 0.037, -0.122, 0.017, olhos); olho(c, 0.098, -0.118, 0.014, olhos);
      if (F.estrelas) { c.fillStyle = "#e8dcff"; for (let i = 0; i < 16; i++) c.fill(bola(-0.13 + ((i * 0.37) % 1) * 0.13, -0.27 + ((i * 0.61) % 1) * 0.28, 0.003 + (i % 3) * 0.002)); }
      return;
    }
    if (F.juba) { const p = new Path2D(); for (let i = 0; i <= 22; i++) { const a = -0.35 + (i / 22) * (T * 0.86) + 1.1, r = i % 2 ? 0.25 : 0.185; p[i ? "lineTo" : "moveTo"](-0.02 + Math.cos(a) * r * 0.95, -0.12 + Math.sin(a) * r); } p.closePath(); pinta(c, p, cab); }
    if (F.cobras) for (let i = 0; i < 7; i++) { const a = -2.9 + i * 0.36, r = 0.15 + (i % 2) * 0.05, x = Math.cos(a) * r, y = -0.13 + Math.sin(a) * r * 1.15; risco(c, `M0,-.13 Q${x * 0.4 - 0.05},${y - 0.01} ${x},${y}`, TRACO, 0.05); risco(c, `M0,-.13 Q${x * 0.4 - 0.05},${y - 0.01} ${x},${y}`, cab, 0.034); pinta(c, bola(x, y, 0.028, 0.022), cab, 0.008); c.fillStyle = "#ffd040"; c.fill(bola(x + 0.008, y - 0.005, 0.006)); }
    else if (F.longo) pinta(c, P("M-.02,-.27 C-.17,-.29 -.18,-.1 -.17,.1 C-.12,.16 -.06,.13 -.04,.06 L.02,-.1Z"), cab);
    else if (!F.elmo && !F.juba && !F.escamas) pinta(c, P("M.09,-.24 C.0,-.32 -.14,-.27 -.15,-.13 C-.16,-.04 -.12,.02 -.07,.03 L-.03,-.1Z"), cab);
    if (F.chifres) { chifre(c, -0.045, -0.2, -1, F.chifres > 1 ? 1.15 : 0.8); }
    // rosto
    if (F.focinho || F.escamas) { pinta(c, P("M-.1,-.1 C-.12,-.25 .04,-.27 .08,-.17 C.13,-.17 .185,-.14 .185,-.1 C.19,-.05 .15,-.035 .12,-.03 C.09,.02 .0,.03 -.05,.0 C-.08,-.02 -.1,-.05 -.1,-.1Z"), F.pele); c.fillStyle = "#1c0608"; c.fill(bola(0.172, -0.128, 0.017, 0.012)); morde(c, 0.105, -0.055, 0.062, 0.05); }
    else { pinta(c, P("M-.1,-.11 C-.11,-.25 .1,-.27 .112,-.15 L.142,-.098 L.114,-.085 C.12,-.03 .07,.012 .03,.012 C-.04,.012 -.09,-.03 -.1,-.11Z"), F.pele); morde(c, 0.068, -0.052, 0.042, 0.034); pinta(c, bola(-0.055, -0.105, 0.02, 0.028), F.pele, 0.008); }
    risco(c, "M.005,-.165 L.06,-.142 M.082,-.146 L.122,-.158", F.juba || F.escamas ? tom(F.pele, -0.55) : TRACO, 0.022);
    olho(c, 0.04, -0.12, 0.02, olhos); olho(c, 0.1, -0.122, 0.016, olhos);
    if (F.barba) { const b = F.barba; pinta(c, P(`M-.07,-.09 C-.05,-.03 .0,-.035 .02,-.07 Q.07,-.085 .118,-.07 C.135,-.02 .11,${0.03 + b * 0.7} .06,${0.04 + b} C.0,${0.03 + b * 0.8} -.07,.01 -.07,-.09Z`), cab); risco(c, `M.0,.0 Q.02,${b * 0.5} .045,${b * 0.85} M.06,.0 Q.07,${b * 0.4} .06,${b * 0.7}`, tom(cab, 0.25), 0.007); morde(c, 0.072, -0.045, 0.034, 0.026); }
    if (!F.elmo && !F.juba && !F.escamas && !F.cobras) pinta(c, P("M.115,-.17 C.12,-.29 -.09,-.31 -.13,-.15 C-.08,-.2 -.03,-.2 .0,-.185 C.04,-.215 .08,-.2 .115,-.17Z"), cab);
    if (F.chifres) chifre(c, 0.03, -0.215, F.chifres > 1 ? 1 : -1, F.chifres > 1 ? 1.15 : 0.9);
    if (F.elmo) { pinta(c, P("M-.17,-.26 C-.12,-.4 .1,-.41 .13,-.27 L.07,-.24 C.02,-.3 -.08,-.28 -.1,-.18 C-.12,-.08 -.15,-.0 -.2,.02 C-.17,-.1 -.2,-.18 -.17,-.26Z"), "#b3242c"); pinta(c, P("M-.12,-.02 C-.14,-.27 .1,-.33 .125,-.17 L.135,-.155 L.03,-.15 L.02,-.02 L-.03,.03 C-.09,.03 -.12,.0 -.12,-.02Z"), "#b98d3c"); risco(c, "M.03,-.15 L.128,-.158", "#ffe09a", 0.01); }
    if (F.coroa) { pinta(c, P("M-.12,-.2 L-.135,-.31 L-.075,-.255 L-.03,-.345 L.02,-.262 L.08,-.33 L.1,-.255 L.145,-.29 L.125,-.19 C.05,-.23 -.05,-.235 -.12,-.2Z"), "#d9a53a"); for (const x of [-0.06, 0.01, 0.075]) { c.fillStyle = "#ff3b2a"; c.fill(bola(x, -0.232, 0.011)); } }
    if (F.ferida) risco(c, "M-.02,-.2 L.02,-.16 M-.01,-.17 L.01,-.19", "#7a1a18", 0.008);
    if (F.heroi) {      // a pele do leão de Nemeia faz de capuz
      pinta(c, P("M-.2,.16 C-.27,-.06 -.2,-.34 -.01,-.345 C.09,-.345 .15,-.29 .165,-.205 L.125,-.215 L.105,-.175 L.07,-.215 L.035,-.175 L.0,-.2 C-.05,-.15 -.05,-.02 -.09,.13Z"), "#cf9438"); pinta(c, bola(-0.09, -0.325, 0.04, 0.045), "#a86c22", 0.011); pinta(c, bola(0.02, -0.352, 0.032, 0.036), "#cf9438", 0.011);
      c.fillStyle = "#fff4d8"; for (const x of [0.052, 0.088, 0.125]) c.fill(P(`M${x - 0.013},-.215 L${x + 0.013},-.215 L${x},-.17Z`)); c.fillStyle = "#1c0a04"; c.fill(bola(0.055, -0.275, 0.014, 0.01)); risco(c, "M-.15,-.2 Q-.19,-.05 -.15,.1 M-.1,-.25 Q-.13,-.1 -.11,.06", "#7a4a14", 0.014);
    }
  }

  function tronco(c, F) {
    const g = F.g, x = (v) => (v * g).toFixed(4), corpo = P(`M${x(-0.085)},.03 C${x(-0.1)},-.08 ${x(-0.17)},-.15 ${x(-0.165)},-.27 C${x(-0.14)},-.35 ${x(-0.06)},-.36 0,-.365 C${x(0.07)},-.36 ${x(0.15)},-.34 ${x(0.165)},-.26 C${x(0.165)},-.15 ${x(0.1)},-.08 ${x(0.09)},.03Z`);
    pinta(c, corpo, F.tunica ? F.pano : F.pele, 0.014); const s = "rgba(30,6,8,.6)", h = "rgba(255,226,180,.3)";
    if (F.tunica) { risco(c, `M${x(-0.09)},-.3 Q${x(0)},-.16 ${x(-0.03)},.0 M${x(0.1)},-.3 Q${x(0.05)},-.15 ${x(0.03)},.0 M${x(0)},-.33 Q${x(0.02)},-.2 0,.0`, s, 0.011); pinta(c, P(`M${x(-0.13)},-.34 L${x(-0.03)},-.355 L${x(0.1)},-.02 L${x(0.0)},.0Z`), tom0(F.pano, 0.22), 0.009); pinta(c, bola(-0.075 * g, -0.315, 0.022), "#d9a53a", 0.008); }
    else {
      risco(c, `M${x(0.0)},-.215 C${x(0.05)},-.18 ${x(0.11)},-.19 ${x(0.14)},-.235 M${x(0.0)},-.215 C${x(-0.04)},-.18 ${x(-0.1)},-.185 ${x(-0.135)},-.235 M${x(0.005)},-.3 L${x(0.01)},-.02 M${x(-0.06)},-.13 L${x(0.075)},-.13 M${x(-0.055)},-.08 L${x(0.07)},-.08`, s, 0.012);
      risco(c, `M${x(-0.11)},-.28 Q${x(-0.07)},-.31 ${x(-0.02)},-.28 M${x(0.03)},-.28 Q${x(0.08)},-.31 ${x(0.12)},-.27`, h, 0.016);
      if (F.costelas) risco(c, `M${x(-0.1)},-.17 Q${x(0)},-.13 ${x(0.1)},-.17 M${x(-0.09)},-.14 Q${x(0)},-.1 ${x(0.09)},-.14 M${x(-0.08)},-.11 Q${x(0)},-.07 ${x(0.08)},-.11`, s, 0.012);
      if (F.escamas) for (let i = 0; i < 6; i++) risco(c, `M${x(-0.06 + i * 0.004)},${-0.29 + i * 0.052} Q${x(0.02)},${-0.262 + i * 0.052} ${x(0.1 - i * 0.006)},${-0.29 + i * 0.052}`, "rgba(220,240,170,.55)", 0.013);
      if (F.armadura) { pinta(c, P(`M${x(-0.13)},-.335 L${x(-0.05)},-.345 Q${x(0.02)},-.3 ${x(0.08)},-.34 L${x(0.14)},-.32 C${x(0.15)},-.18 ${x(0.1)},-.1 ${x(0.09)},-.04 L${x(-0.085)},-.04 C${x(-0.1)},-.12 ${x(-0.15)},-.2 ${x(-0.13)},-.335Z`), "#b98d3c", 0.011); risco(c, `M${x(-0.09)},-.21 Q${x(-0.04)},-.17 ${x(0.01)},-.215 Q${x(0.06)},-.17 ${x(0.11)},-.215 M${x(0.01)},-.2 L${x(0.01)},-.06`, "#5a3c12", 0.012); }
      if (F.ferida) { c.fillStyle = "#6a0f12"; c.fill(P(`M${x(0.02)},-.12 q.04,-.03 .06,.01 q-.01,.05 -.05,.05 q-.03,-.02 -.01,-.06Z`)); risco(c, `M${x(0.05)},-.07 L${x(0.055)},.0`, "#a01a1a", 0.012); }
    }
    pinta(c, P(`M${x(-0.1)},-.012 L${x(0.1)},-.012 L${x(0.1)},.035 L${x(-0.1)},.035Z`), "#7a4a20", 0.01); pinta(c, bola(0.02, 0.011, 0.027), "#d9a53a", 0.009);
  }
  const tom0 = (h, k) => { const m = tom(h, k).match(/\d+/g); return "#" + m.map((v) => Number(v).toString(16).padStart(2, "0")).join(""); };
  function saia(c, F) {
    const g = F.g, l = F.saia || 0.15, a = F.saia ? 0.17 + l * 0.12 : 0.115, p = new Path2D(); p.moveTo(-0.098 * g, 0); p.lineTo(0.1 * g, 0); p.quadraticCurveTo(a, l * 0.6, a * 1.02, l);
    for (let i = 5; i >= 0; i--) p.lineTo(-a + (i / 6) * a * 2 + (i % 2 ? 0.012 : -0.008), l + (i % 2 ? 0.026 : -0.014)); p.quadraticCurveTo(-a, l * 0.6, -0.098 * g, 0); pinta(c, p, F.pano);
    risco(c, [-0.55, -0.15, 0.25, 0.62].map((u) => `M${u * 0.09},.02 Q${u * a * 0.8},${l * 0.5} ${u * a},${l * 0.92}`).join(" "), "rgba(12,2,8,.5)", 0.012);
    if (F.saia) risco(c, `M${-a * 0.98},${l * 0.9} Q0,${l * 0.97} ${a * 0.98},${l * 0.9}`, F.estrelas ? "#8f7be0" : "#c99a3a", 0.012);
    if (F.estrelas) { c.fillStyle = "#e8dcff"; for (let i = 0; i < 26; i++) c.fill(bola((((i * 0.37) % 1) - 0.5) * a * 1.5, 0.04 + ((i * 0.61) % 1) * (l - 0.07), 0.003 + (i % 3) * 0.002)); }
  }
  const ARMAS = {
    luz(c) { c.save(); c.shadowColor = "#ffcf5a"; c.shadowBlur = 30; pinta(c, P("M-.02,.1 L.02,.1 L.036,-.12 C.11,-.2 .11,-.42 .0,-.47 C-.11,-.42 -.11,-.2 -.036,-.12Z"), "#ffd766", 0.013); c.restore(); c.fillStyle = "#fffbe6"; c.fill(P("M-.012,-.1 L.012,-.1 C.05,-.2 .05,-.36 0,-.42 C-.05,-.36 -.05,-.2 -.012,-.1Z")); risco(c, "M-.025,.07 L.025,.04 M-.025,.02 L.028,-.01 M-.028,-.03 L.03,-.06", "#7a4a14", 0.014); },
    foice(c) { pinta(c, P("M-.014,-.52 L.014,-.52 L.016,.3 L-.016,.3Z"), "#6b4a2a", 0.01); pinta(c, P("M-.03,-.53 C.1,-.62 .32,-.56 .4,-.3 C.28,-.44 .12,-.47 -.02,-.45Z"), "#c9ced6", 0.012); },
    remo(c) { pinta(c, P("M-.013,-.5 L.013,-.5 L.014,.18 L-.014,.18Z"), "#6b4a2a", 0.01); pinta(c, P("M-.018,.14 L.018,.14 C.07,.2 .06,.38 0,.42 C-.06,.38 -.07,.2 -.018,.14Z"), "#80592f", 0.012); pinta(c, bola(0, -0.52, 0.04), "#3fae9a", 0.01); },
    tocha(c) { pinta(c, P("M-.018,-.1 L.018,-.1 L.012,.12 L-.012,.12Z"), "#6b4a2a", 0.01); pinta(c, P("M-.04,-.15 L.04,-.15 L.024,-.09 L-.024,-.09Z"), "#b98d3c", 0.01); },
    clava(c) { pinta(c, P("M-.018,.1 L.018,.1 L.03,-.12 C.09,-.2 .09,-.38 .0,-.42 C-.09,-.38 -.09,-.2 -.03,-.12Z"), "#6e4a28", 0.013); c.fillStyle = "#c9c2b0"; for (const [x, y] of [[-0.06, -0.3], [0.055, -0.24], [0.06, -0.34], [-0.04, -0.2], [0, -0.38]]) pinta(c, P(`M${x - 0.02},${y + 0.012} L${x + Math.sign(x || 1) * 0.045},${y - 0.012} L${x + 0.012},${y + 0.022}Z`), "#c9c2b0", 0.007); },
    escudo(c) { pinta(c, bola(0.02, 0.02, 0.15), "#b98d3c", 0.014); pinta(c, bola(0.02, 0.02, 0.105), "#8c2323", 0.01); risco(c, "M-.05,-.03 L.02,.08 L.09,-.03 M.02,-.055 L.02,.04", "#ffdf9a", 0.016); pinta(c, bola(0.02, 0.02, 0.02), "#d9a53a", 0.008); },
    jarro(c) { pinta(c, P("M-.03,-.18 L.05,-.18 L.04,-.14 C.12,-.1 .12,.05 .03,.09 L-.03,.09 C-.11,.05 -.11,-.1 -.02,-.14Z"), "#b2643a", 0.013); risco(c, "M-.085,-.05 L.095,-.05 M-.09,-.015 L.1,-.015", "#2a1210", 0.01); c.fillStyle = "#1a0a0a"; c.fill(bola(0.06, 0.03, 0.012)); c.fill(bola(-0.04, 0.045, 0.01)); },
    tigela(c) { pinta(c, P("M-.075,-.02 L.095,-.02 C.09,.05 .04,.07 .01,.07 C-.03,.07 -.07,.05 -.075,-.02Z"), "#b98d3c", 0.012); c.fillStyle = "#1a0a0a"; c.fill(bola(0.01, -0.02, 0.075, 0.014)); },
    chicote(c) { pinta(c, P("M-.016,-.06 L.016,-.06 L.014,.08 L-.014,.08Z"), "#4a2a1a", 0.01); },
  };
  const pronto = new Map();
  /** Pinta as peças de um vilão na nitidez pedida (px por altura). Quem chama pede um por quadro. */
  function boneco(cat, px, idade = 0) {
    const k = px > 300 ? 560 : 300, chave = `${cat}:${idade}`, a = pronto.get(chave); if (a && a.k >= k) return a;
    const F = FICHAS[cat] || HEROI, g = F.g, m = Math.sqrt(g), b = { k, F, cat, idade };
    const peca = (n, x0, y0, x1, y1, f) => pecaCrua(n, x0, y0, x1, y1, (c) => { f(c); if (String(idade)[0] === "#") { c.globalCompositeOperation = "source-atop"; c.shadowBlur = 0; c.fillStyle = idade; c.fillRect(-2, -2, 4, 4); }      // silhueta de uma cor: vira o contorno luminoso
    else if (idade === "pedra") {      // petrificado: sem cor nenhuma, em volta de #8a8a8a, com rachaduras
      const k = c.canvas, d = c.getImageData(0, 0, k.width, k.height), a = d.data; for (let i = 0; i < a.length; i += 4) if (a[i + 3]) { const l = (a[i] * 0.3 + a[i + 1] * 0.59 + a[i + 2] * 0.11) / 255; a[i] = a[i + 1] = a[i + 2] = Math.min(214, 138 * (0.38 + 1.15 * l)); } c.putImageData(d, 0, 0);
      c.globalCompositeOperation = "source-atop"; c.shadowBlur = 0; risco(c, "M-.12,-.36 L-.05,-.24 L-.09,-.14 L.0,-.03 L-.03,.08 L.03,.2 M.1,-.3 L.05,-.2 L.1,-.1 M-.05,-.24 L.02,-.2", "#2a2624", 0.014);
    } else if (idade) { c.globalCompositeOperation = "source-atop"; c.shadowBlur = 0; c.fillStyle = `rgba(16,3,6,${idade * 0.1})`; c.fillRect(-2, -2, 4, 4); } });      // erro velho escurece
    b.cab = peca(k, -0.3, -0.46, 0.3, 0.3, (c) => cabeca(c, F)); b.tro = peca(k, -0.26, -0.4, 0.26, 0.07, (c) => tronco(c, F)); b.sai = peca(k, -0.27, -0.03, 0.27, 0.48, (c) => saia(c, F));
    const manga = F.tunica && !F.caveira ? F.pano : F.pele, garras = (c, y) => { for (const x of [-0.03, 0, 0.03]) pinta(c, P(`M${x - 0.012},${y} L${x + 0.012},${y} L${x + 0.004},${y + 0.045}Z`), "#efe2c0", 0.007); };
    b.bra = peca(k, -0.11, -0.09, 0.11, 0.26, (c) => pinta(c, membro(0.056 * m, 0.04 * m, 0.17), F.capuz ? F.pano : manga));
    b.ant = peca(k, -0.11, -0.08, 0.11, 0.3, (c) => { if (F.garras) garras(c, 0.2); pinta(c, membro(0.043 * m, 0.03 * m, 0.15), F.pele); pinta(c, bola(0.004, 0.185, 0.046 * m, 0.044 * m), F.pele); risco(c, "M-.02,.19 L-.015,.215 M.005,.195 L.006,.222 M.028,.19 L.024,.214", "rgba(30,6,8,.6)", 0.007); F.heroi ? pinta(c, P(`M${-0.044 * m},.07 L${0.044 * m},.07 L${0.04 * m},.15 L${-0.04 * m},.15Z`), "#d9a53a", 0.011) : algema(c, 0.13, 0.042 * m); });
    b.cox = peca(k, -0.13, -0.1, 0.13, 0.31, (c) => pinta(c, membro(0.076 * m, 0.05 * m, 0.21), F.pele));
    b.can = peca(k, -0.12, -0.08, 0.17, 0.27, (c) => { pinta(c, membro(0.05 * m, 0.032 * m, 0.18, 1.3), F.pele); pinta(c, P(`M${-0.045 * m},.165 C${-0.05 * m},.225 -.04,.232 0,.232 L.105,.232 C.12,.2 .07,.18 .035,.165Z`), F.garras ? F.pele : "#5a3a22", 0.012); if (F.armadura) pinta(c, P("M-.04,.0 L.045,.0 L.034,.15 L-.032,.15Z"), "#b98d3c", 0.01); F.heroi || algema(c, 0.145, 0.04 * m); });
    if (F.arma) b.arm = peca(k, -0.2, -0.66, 0.46, 0.46, (c) => ARMAS[F.arma](c));
    if (F.asas) b.asa = peca(k, -0.62, -0.5, 0.08, 0.34, (c) => { pinta(c, P("M0,0 C-.12,-.2 -.3,-.42 -.56,-.44 C-.5,-.32 -.55,-.2 -.58,-.05 C-.48,-.08 -.42,-.02 -.42,.1 C-.34,.02 -.26,.08 -.24,.2 C-.16,.1 -.08,.12 0,.14Z"), F.asas); risco(c, "M0,.02 C-.14,-.16 -.3,-.36 -.55,-.43 M-.1,-.1 Q-.35,-.12 -.57,-.06 M-.08,-.05 Q-.28,.0 -.41,.09 M-.05,.02 Q-.16,.08 -.24,.19", tom(F.asas, -0.5), 0.016); });
    if (F.roda) b.rod = peca(k, -0.34, -0.34, 0.34, 0.34, (c) => { const p = bola(0, 0, 0.3); p.addPath(bola(0, 0, 0.23)); c.save(); c.fillStyle = "#6b4426"; c.fill(p, "evenodd"); c.restore(); c.strokeStyle = TRACO; c.lineWidth = 0.014; c.stroke(p); for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 4; risco(c, `M${Math.cos(a) * 0.23},${Math.sin(a) * 0.23} L${-Math.cos(a) * 0.23},${-Math.sin(a) * 0.23}`, TRACO, 0.042); risco(c, `M${Math.cos(a) * 0.23},${Math.sin(a) * 0.23} L${-Math.cos(a) * 0.23},${-Math.sin(a) * 0.23}`, "#8a5a30", 0.026); } for (let i = 0; i < 8; i++) { c.fillStyle = "#d9a53a"; c.fill(bola(Math.cos((i * T) / 8) * 0.265, Math.sin((i * T) / 8) * 0.265, 0.014)); } pinta(c, bola(0, 0, 0.05), "#b98d3c", 0.01); });
    if (F.pedra) b.ped = peca(k, -0.28, -0.28, 0.28, 0.28, (c) => { const p = new Path2D(); for (let i = 0; i < 13; i++) { const a = (i * T) / 13, r = 0.235 + 0.025 * Math.sin(i * 2.7); p[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r); } p.closePath(); pinta(c, p, "#6f6660", 0.016, 0.6); risco(c, "M-.12,-.1 L-.02,-.05 L.03,-.14 M.05,.03 L.13,.0 M-.1,.08 L-.03,.12 L.0,.05 M-.02,-.05 L.0,.05", "#2a1c1a", 0.012); });
    if (F.abutre) b.abu = peca(k, -0.2, -0.24, 0.2, 0.12, (c) => { pinta(c, P("M-.17,.06 C-.12,-.06 -.02,-.12 .05,-.09 C.1,-.04 .06,.05 -.02,.08Z"), "#3a2a2c", 0.011); pinta(c, P("M.02,-.06 C.02,-.14 .06,-.19 .1,-.18 C.14,-.17 .13,-.12 .1,-.11 L.07,-.05Z"), "#c98a7a", 0.01); pinta(c, P("M.12,-.165 L.18,-.12 L.12,-.125Z"), "#e0b040", 0.008); c.fillStyle = "#ffd040"; c.fill(bola(0.105, -0.15, 0.009)); });
    pronto.set(chave, b); return b;
  }

  // ---- montagem
  const poe = (c, p, x, y, a = 0, sx = 1, sy = 1) => { c.save(); c.translate(x, y); if (a) c.rotate(a); if (sx !== 1 || sy !== 1) c.scale(sx, sy); c.drawImage(p.im, p.x, p.y, p.w, p.h); c.restore(); };
  /** Dois ossos do ponto A até o alvo B; `d` diz para que lado o joelho ou o cotovelo dobra. */
  function ossos(c, p1, p2, ax, ay, bx, by, l1, l2, d) {
    let dx = bx - ax, dy = by - ay, r = Math.hypot(dx, dy) || 0.001; const max = (l1 + l2) * 0.995; if (r > max) { dx *= max / r; dy *= max / r; r = max; }
    const a = Math.atan2(dy, dx), k = Math.acos(Math.max(-1, Math.min(1, (l1 * l1 + r * r - l2 * l2) / (2 * l1 * r)))) * d, jx = ax + Math.cos(a + k) * l1, jy = ay + Math.sin(a + k) * l1, fx = ax + dx, fy = ay + dy;
    const a1 = Math.atan2(jy - ay, jx - ax) - Math.PI / 2, a2 = Math.atan2(fy - jy, fx - jx) - Math.PI / 2; return { desenha() { poe(c, p1, ax, ay, a1); poe(c, p2, jx, jy, a2); }, x: fx, y: fy, a: a2 };
  }
  function corda(c, d, cor, w) { c.lineCap = "round"; c.strokeStyle = TRACO; c.lineWidth = w + 0.022; c.stroke(d); c.strokeStyle = cor; c.lineWidth = w; c.stroke(d); }

  /** Desenha o vilão na pose `p`. O contexto já está nos pés dele, com a altura valendo 1 e virado para a direita. */
  /** Pergaminho aberto entre as duas mãos: quem confere, lê; a clava fica encostada no chão. */
  function pergaminho(c, a, b, so) {
    const x = (a.x + b.x) / 2 + 0.02, y = (a.y + b.y) / 2 - 0.03; c.save(); c.translate(x, y); c.rotate(-0.12);
    pinta(c, P("M-.125,-.11 L.125,-.11 L.115,.13 L-.115,.13Z"), so || "#f4e3b4", 0.011); if (!so) risco(c, "M-.08,-.06 L.08,-.06 M-.08,-.025 L.06,-.025 M-.075,.01 L.075,.01 M-.075,.045 L.03,.045 M-.07,.08 L.06,.08", "#7a5a2c", 0.008);
    for (const k of [-0.115, 0.13]) pinta(c, P(`M-.15,${k - 0.018} L.15,${k - 0.018} L.15,${k + 0.018} L-.15,${k + 0.018}Z`), so || "#b98d3c", 0.01); c.restore();
  }
  function desenha(c, b, p, t, est = {}) {
    const F = b.F, so = b.idade === "pedra" ? "#8a8a8a" : String(b.idade)[0] === "#" ? b.idade : "", hy = -0.43 + 0.17 * p.cr, s = Math.sin(p.lean), k = Math.cos(p.lean), ox = s * 0.31, oy = hy - k * 0.31, em = (x, y) => [ox + x * k - y * s, oy + x * s + y * k], e = est.esforco || 0;
    const [cx, cy] = em(0.02, -0.055), larg = Math.sqrt(F.g), fogo = est.fogo;
    if (F.asas) { const bate = Math.sin(t * (4 + e * 9)) * 0.35 + (p.voa || 0) * 0.3; poe(c, b.asa, ...em(0.05, 0.05), p.lean - 0.15 - bate * 0.7, 0.85, 1); }
    if (F.roda) { poe(c, b.rod, ...em(-0.05, 0.1), t * (1.5 + e * 6)); if (fogo) for (let i = 0; i < 5; i++) { const a = t * (1.5 + e * 6) + i * 1.257, [x, y] = em(-0.05 + Math.cos(a) * 0.28, 0.1 + Math.sin(a) * 0.28); fogo(x, y, 0.08, 0.17, i); } }
    if (F.cauda) { const w = Math.sin(t * 3) * 0.08, d = new Path2D(); d.moveTo(-0.05, hy + 0.02); const fx = -0.42 + w, fy = hy - (F.cauda === "lisa" ? -0.2 : 0.3) + w; d.bezierCurveTo(-0.3, hy + 0.22, -0.55, hy + 0.05 - w, fx, fy); corda(c, d, so || (F.cauda === "cobra" ? "#4f8a44" : F.pele), F.cauda === "lisa" ? 0.07 : 0.045); if (F.cauda === "ferrao") pinta(c, P(`M${fx - 0.03},${fy + 0.01} q.02,-.1 .13,-.06 q-.06,.0 -.07,.08Z`), so || "#c9a24a", 0.01); if (F.cauda === "cobra") { pinta(c, bola(fx + 0.02, fy - 0.01, 0.05, 0.035), so || "#4f8a44", 0.01); c.fillStyle = "#ffd040"; c.fill(bola(fx + 0.04, fy - 0.02, 0.01)); } }
    const bl = ossos(c, b.bra, b.ant, ...em(0.115 * larg, 0.03), ox + 0.1 + p.lx, oy + p.ly, 0.17, 0.19, 1), pl = ossos(c, b.cox, b.can, 0.05 * larg, hy + 0.02, p.fx, p.fy - 0.03, 0.21, 0.2, -1);
    bl.desenha(); pl.desenha(); c.save(); c.globalAlpha *= 0.42; c.restore();
    const pn = ossos(c, b.cox, b.can, -0.045 * larg, hy + 0.02, p.nx, p.ny - 0.03, 0.21, 0.2, -1); pn.desenha();
    if (F.cabecas === 5) for (let i = 0; i < 4; i++) { const w = Math.sin(t * (1.6 + e * 2) + i * 1.7) * 0.07, [x0, y0] = em(0.02 - i * 0.03, 0.02), [x1, y1] = em(0.24 - i * 0.17 + w, -0.3 - (i % 3) * 0.09 + w * 0.5), d = new Path2D(); d.moveTo(x0, y0); d.quadraticCurveTo(x0 + (x1 - x0) * 0.1 - 0.05, y1 + 0.12, x1, y1); corda(c, d, so || F.pele, 0.055); poe(c, b.cab, x1 - 0.01, y1 + 0.05, p.cab + w * 2 + (i > 1 ? -0.25 : 0.05), i > 1 ? -0.62 : 0.62, 0.62); }
    if (F.cabecas === 2) poe(c, b.cab, cx + 0.12, cy + 0.02, p.lean * 0.5 + p.cab + 0.18 + Math.sin(t * 2.3) * 0.06, 0.88, 0.88);
    poe(c, b.tro, 0, hy, p.lean); poe(c, b.sai, 0, hy + 0.02, p.lean * 0.25 + Math.sin(t * 2.4) * 0.03 + (p.pano || 0), 1, 1 - p.cr * 0.3);
    if (F.chamas && fogo) for (let i = 0; i < 4; i++) fogo(cx - 0.09 + i * 0.045, cy - 0.19, 0.055, 0.19 + e * 0.12, i);
    poe(c, b.cab, F.cabecas === 2 ? cx - 0.09 : cx, cy, p.lean * 0.5 + p.cab, F.cabecas === 5 ? 0.85 : 1, F.cabecas === 5 ? 0.85 : 1);
    const bn = ossos(c, b.bra, b.ant, ...em(-0.115 * larg, 0.02), ox - 0.08 + p.mx, oy + p.my, 0.17, 0.19, 1), aa = p.arma != null ? p.arma : bn.a + (F.arma === "escudo" || F.arma === "jarro" || F.arma === "tigela" ? -bn.a : F.arma === "tocha" ? Math.PI * 0.9 : 0.35);
    if (est.le) poe(c, b.arm, -0.36, -0.5, Math.PI + 0.1); else if (F.arma && F.arma !== "escudo") poe(c, b.arm, bn.x, bn.y, aa); if (F.arma === "tocha" && fogo) { const x = bn.x - Math.sin(aa) * -0.15, y = bn.y - Math.cos(aa) * 0.15; fogo(x, y, 0.06, 0.24 + e * 0.1, 1); }
    if (F.arma === "chicote") { const d = new Path2D(), w = Math.sin(t * 6) * 0.12; d.moveTo(bn.x, bn.y); d.bezierCurveTo(bn.x + 0.2, bn.y - 0.2 + w, bn.x + 0.3, bn.y + 0.2 - w, bn.x + 0.5, bn.y - 0.05 + w); corda(c, d, so || "#8a4a26", 0.018); }
    bn.desenha(); if (est.le) pergaminho(c, bn, bl, so); if (F.arma === "escudo") poe(c, b.arm, bn.x, bn.y);
    if (F.abutre) { const w = Math.sin(t * 5) * 0.06; poe(c, b.abu, ...em(-0.2, -0.08 + w * 0.3), w); }
    if (F.arma === "jarro") { c.fillStyle = "#7fd0f0"; for (let i = 0; i < 5; i++) { const q = (t * 1.3 + i * 0.2) % 1; c.globalAlpha *= 1; c.fill(bola(bn.x + 0.06 - (i % 2) * 0.1, bn.y + 0.04 + q * q * 0.4, 0.012 * (1 - q * 0.4), 0.018)); } }
    return { cab: [cx, cy - 0.13], arma: [bn.x, bn.y, aa], mao2: [bl.x, bl.y] };
  }
  /** Estátua inteira numa imagem só: o vilão vencido, em pedra. */
  const POSE_PEDRA = { lean: -0.2, cr: 0.14, cab: -0.35, mx: -0.2, my: -0.08, lx: 0.26, ly: -0.12, nx: -0.16, ny: 0, fx: 0.17, fy: 0, pano: 0 };
  const estatua = (cat, px) => peca(px * 1.5, -0.8, -1.3, 0.8, 0.1, (c) => desenha(c, boneco(cat, px, "pedra"), POSE_PEDRA, 1, {}));
  window.Elenco = { FICHAS, boneco, desenha, estatua, POSE_PEDRA, peca, pinta, T };
})();
