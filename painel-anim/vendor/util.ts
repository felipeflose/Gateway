import { Easing, interpolate } from "remotion";

export const FPS = 30;

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

/** progresso 0..1 entre start e start+len (em frames), com easing */
export const prog = (
  frame: number,
  start: number,
  len: number,
  ease: (t: number) => number = Easing.out(Easing.cubic),
) =>
  interpolate(frame, [start, start + len], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: ease,
  });

/** fade de saida nos ultimos n frames */
export const outro = (frame: number, dur: number, n = 8) =>
  interpolate(frame, [dur - n, dur], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

/** PRNG deterministico (mulberry32) */
export const rng = (seed: number) => {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

export const hash = (s: string) => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
};

/** zona reservada pra marca opcional (canto superior) e pra legenda (base) */
export const safe = (W: number, H: number, legenda = true) => {
  const u = Math.min(W, H) / 100;
  return {
    u,
    top: H * 0.11, // abaixo da faixa da marca
    bottom: H * (legenda ? (H > W ? 0.8 : 0.78) : H > W ? 0.88 : 0.9), // acima da legenda, quando ha
    left: W * 0.08,
    right: W * 0.92,
  };
};

export type Pt = { x: number; y: number; w: number; h: number };

/** posicoes de n etapas de um fluxo: coluna no vertical, linha no horizontal */
export const flowLayout = (n: number, W: number, H: number, topY: number, botY: number): Pt[] => {
  const vertical = H > W * 1.1;
  const out: Pt[] = [];
  if (vertical) {
    const gap = (botY - topY) / n;
    const h = Math.min(gap * 0.62, H * 0.115);
    const w = W * 0.68;
    for (let i = 0; i < n; i++) out.push({ x: W / 2, y: topY + gap * (i + 0.5), w, h });
  } else {
    const left = W * 0.08;
    const span = W * 0.84;
    const gap = span / n;
    const w = Math.min(gap * 0.72, W * 0.22);
    const h = Math.min((botY - topY) * 0.42, H * 0.22);
    const y = (topY + botY) / 2;
    for (let i = 0; i < n; i++) out.push({ x: left + gap * (i + 0.5), y, w, h });
  }
  return out;
};

/** ponto na borda de a na direcao de b (pra setas nao entrarem nos cartoes) */
export const edge = (a: Pt, b: Pt, pad = 10) => {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  if (Math.abs(dy) * a.w > Math.abs(dx) * a.h) {
    const s = Math.sign(dy);
    return { x: a.x + (dx * (a.h / 2 + pad)) / Math.abs(dy), y: a.y + s * (a.h / 2 + pad) };
  }
  const s = Math.sign(dx);
  return { x: a.x + s * (a.w / 2 + pad), y: a.y + (dy * (a.w / 2 + pad)) / Math.abs(dx || 1) };
};

/** divide **termo** em partes pra destacar termos em ingles */
export const splitMarks = (t: string) =>
  t.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).map((p) =>
    p.startsWith("**") ? { t: p.slice(2, -2), hi: true } : { t: p, hi: false },
  );

export const stripMarks = (t = "") => t.replace(/\*\*/g, "");

/** quebra um rotulo em ate 2 linhas quando passa de maxChars */
export const quebra = (t: string, maxChars: number): string[] => {
  if (t.length <= maxChars || !t.includes(" ")) return [t];
  const ws = t.split(" ");
  let best = [t];
  let bestLen = Infinity;
  for (let i = 1; i < ws.length; i++) {
    const a = ws.slice(0, i).join(" ");
    const b = ws.slice(i).join(" ");
    const m = Math.max(a.length, b.length);
    if (m < bestLen) { bestLen = m; best = [a, b]; }
  }
  return best;
};

/** frames de entrada dos n itens de um fluxo/lista (mesma conta em todos os estilos e nos efeitos sonoros) */
export const tempoItens = (n: number, dur: number, r: { base: number; fator: number; min: number }, passo = 1) => {
  const step = Math.max(r.min, Math.floor((dur * r.fator) / Math.max(1, n) / passo) * passo);
  return Array.from({ length: n }, (_, i) => r.base + i * step);
};

/** "-40%", "R$ 1.284.900", "3,5x" -> valor animado de 0 ate o numero, no mesmo formato */
export const contagem = (valor: string, p: number): string => {
  const m = valor.match(/^([^\d]*?)(\d[\d.,]*)(.*)$/);
  if (!m || p >= 1) return valor;
  const [, pre, num, pos] = m;
  const dec = num.match(/^\d+([.,])(\d{1,2})$/);
  if (dec) {
    const alvo = parseFloat(num.replace(",", "."));
    return pre + (alvo * p).toFixed(dec[2].length).replace(".", dec[1]) + pos;
  }
  const alvo = parseInt(num.replace(/[.,]/g, ""), 10);
  const sep = num.includes(".") ? "." : num.includes(",") ? "," : "";
  const atual = String(Math.round(alvo * p));
  return pre + (sep ? atual.replace(/\B(?=(\d{3})+(?!\d))/g, sep) : atual) + pos;
};
