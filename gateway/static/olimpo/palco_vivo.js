// Palco vivo: o motor das cenas em canvas 2D (Tártaro, Ômega, Olimpo, Panteão, Conversar). Sem biblioteca.
// Uma cena só gasta quando está à vista; se o desenho passar do orçamento, ela perde brilho antes de perder fluidez.
// Custo ao vivo: rode custoAnimacao() no console do navegador.
(function () {
  "use strict";
  const PIXELS = 1.6e6, ALVO_MS = 9, cenas = new Set(), pontos = new Map();
  const parado = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  /** Ponto de luz pronto por cor: carimbar imagem custa muito menos que shadowBlur ou gradiente novo por partícula. */
  function ponto(cor) {
    let s = pontos.get(cor);
    if (!s) {
      s = document.createElement("canvas"); s.width = s.height = 64;
      const c = s.getContext("2d"), g = c.createRadialGradient(32, 32, 0, 32, 32, 32);
      g.addColorStop(0, "#fff"); g.addColorStop(0.18, cor); g.addColorStop(1, "transparent");
      c.fillStyle = g; c.fillRect(0, 0, 64, 64); c.globalCompositeOperation = "source-in"; c.globalAlpha = 1;
      const h = c.createRadialGradient(32, 32, 0, 32, 32, 32);
      h.addColorStop(0, "rgba(255,255,255,1)"); h.addColorStop(0.2, cor); h.addColorStop(1, cor); c.fillStyle = h; c.fillRect(0, 0, 64, 64);
      pontos.set(cor, s);
    }
    return s;
  }
  /** Névoa colorida, sem miolo branco: para auras e fogo. */
  function nevoa(cor) {
    const k = "~" + cor; let s = pontos.get(k);
    if (!s) {
      s = document.createElement("canvas"); s.width = s.height = 64;
      const c = s.getContext("2d"), g = c.createRadialGradient(32, 32, 0, 32, 32, 32);
      g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(0.4, "rgba(0,0,0,.62)"); g.addColorStop(1, "rgba(0,0,0,0)");
      c.fillStyle = g; c.fillRect(0, 0, 64, 64); c.globalCompositeOperation = "source-in"; c.fillStyle = cor; c.fillRect(0, 0, 64, 64); pontos.set(k, s);
    }
    return s;
  }
  const carimbo = (c, s, x, y, r, a) => { if (r <= 0 || a <= 0.004) return; c.globalAlpha = Math.min(1, a); c.drawImage(s, x - r, y - r, r * 2, r * 2); };
  const luz = (c, x, y, r, cor, a = 1) => carimbo(c, ponto(cor), x, y, r, a);
  const aura = (c, x, y, r, cor, a = 1) => carimbo(c, nevoa(cor), x, y, r, a);

  /** Fogo sem estado: cada língua é uma névoa que sobe, afina e apaga. `alt` é a altura em px; `aro`, o raio da borda onde ele nasce. */
  function fogo(c, x, y, larg, alt, dentro, fora, t, n, semente = 0, aro = 0) {
    for (let i = 0; i < n; i++) {
      const f = (t * (0.75 + (i % 5) * 0.09) + i * 0.618 + semente) % 1, k = ((i * 0.381966 + semente) % 1) * 2 - 1;
      const px = x + k * larg * (1 - f * 0.86) + Math.sin(t * 5 + i * 1.9) * larg * 0.13 * f, py = y - Math.sqrt(1 - k * k * 0.9) * aro - f * alt * (1 - Math.abs(k) * 0.55), r = (aro ? 0.7 : 1) * larg * (0.66 - f * 0.5) + 2;
      aura(c, px, py, r, f < 0.38 ? dentro : fora, (f < 0.12 ? f / 0.12 : 1 - f * f) * (aro ? 0.6 : 0.85));
    }
  }

  /** Partículas com teto: brasas, faíscas e pó de ouro. */
  function particulas(teto) {
    const l = [], livres = [], BASE = { vx: 0, vy: 0, g: 0, r: 2, t: 0, dur: 1, cor: "#ff9a3c", a: 1, onda: 0 };      // quem morre volta para a reserva
    return {
      l,
      nasce(p) { if (l.length < teto * (cenaAtual ? cenaAtual.q : 1)) l.push(Object.assign(livres.pop() || {}, BASE, p)); },
      desenha(c, dt) {
        let n = 0;
        for (const p of l) {
          p.t += dt; const k = p.t / p.dur; if (k >= 1) { livres.push(p); continue; }
          if (k >= 0) { p.vy += p.g * dt; p.x += p.vx * dt + (p.onda ? Math.sin(p.t * 3 + p.onda) * p.onda * 0.12 : 0); p.y += p.vy * dt; luz(c, p.x, p.y, p.r * (2.6 - k), p.cor, p.a * (k < 0.15 ? k / 0.15 : 1 - k * k)); }
          l[n++] = p;
        }
        l.length = n;
      },
    };
  }

  let cenaAtual = null;
  /** Liga um canvas a um laço de desenho. `quadro(c, L, A, dt, t)`; `fps()` pode mudar com o que a cena mostra. */
  function cena({ nome, canvas, quadro, fps = () => 30, video = null }) {
    for (const x of cenas) if (!x.canvas.isConnected) x.fim();
    const s = { nome, canvas, q: 1, ms: 0, quadros: 0, desde: 0, raf: 0, visivel: true, ultimo: 0, atraso: 0 };
    const c = canvas.getContext("2d");
    function pintar(dt, t) {
      const L = canvas.clientWidth, A = canvas.clientHeight; if (!L || !A) return;
      const d = Math.min(devicePixelRatio || 1, 1.5, Math.sqrt(PIXELS / (L * A))) * (s.q < 0.6 ? 0.75 : 1), w = Math.round(L * d), h = Math.round(A * d);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      c.setTransform(w / L, 0, 0, h / A, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, L, A);
      cenaAtual = s; quadro(c, L, A, dt, t); cenaAtual = null;
    }
    function laco(t) {
      if (!canvas.isConnected) return s.fim();
      if (document.hidden || !s.visivel) { s.raf = 0; if (video) video.pause(); return; }
      s.raf = requestAnimationFrame(laco);
      const passo = 1000 / (fps() * (s.q < 0.6 ? 0.7 : 1)); if (t - s.ultimo < passo - 3) return;
      const real = t - s.ultimo, dt = Math.min(0.08, real / 1000); s.ultimo = t;
      const a = performance.now(); pintar(dt, t / 1000); const ms = performance.now() - a;
      s.ms += (ms - s.ms) * 0.06; s.atraso += (real / passo - s.atraso) * 0.06; s.quadros++;
      // pesado por ~2 s: menos partículas e menos pixels; folgado: volta
      if (s.quadros % 60 === 0) { if (s.ms > ALVO_MS || s.atraso > 1.7) s.q = Math.max(0.4, s.q - 0.2); else if (s.ms < ALVO_MS * 0.5 && s.atraso < 1.2) s.q = Math.min(1, s.q + 0.1); }
    }
    s.acorda = () => {
      if (!canvas.isConnected) return;
      if (parado()) { if (video) video.pause(); pintar(0, 0); return; }
      if (document.hidden || !s.visivel) return;
      if (!s.raf) { s.ultimo = performance.now(); s.desde = s.ultimo; s.quadros = 0; s.atraso = 1; s.raf = requestAnimationFrame(laco); }
      if (video && video.paused) video.play().catch(() => {});
    };
    s.fim = () => { cancelAnimationFrame(s.raf); s.raf = 0; cenas.delete(s); if (io) io.disconnect(); };
    const io = window.IntersectionObserver ? new IntersectionObserver(([x]) => { s.visivel = x.isIntersecting; if (s.visivel) s.acorda(); }) : null;
    if (io) io.observe(canvas);
    cenas.add(s); return s;
  }
  document.addEventListener("visibilitychange", () => { for (const s of cenas) s.acorda(); });

  /** Cor real de um agente (as variáveis --ag-* do CSS). */
  const cores = new Map();
  function corDe(id) {
    if (!cores.has(id)) cores.set(id, (/^[\w-]+$/.test(id) && getComputedStyle(document.documentElement).getPropertyValue(`--ag-${id}`).trim()) || "#d6a84a");
    return cores.get(id);
  }
  window.Palco = { cena, parado, luz, aura, fogo, particulas, corDe };
  window.custoAnimacao = () => [...cenas].filter((s) => s.canvas.isConnected).map((s) => ({
    cena: s.nome, ms_por_quadro: +s.ms.toFixed(2), quadros_por_s: s.raf ? Math.round((s.quadros * 1000) / (performance.now() - s.desde)) : 0, qualidade: +s.q.toFixed(1), pixels: s.canvas.width * s.canvas.height }));
})();
