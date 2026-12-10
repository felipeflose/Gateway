import React from "react";
import type { EstiloDef } from "../types";
import { prog } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Cartaz antigo: impressao de 3 tintas (risografia), meio-tom, registro desalinhado, papel envelhecido, tipo condensado.
// Cada tinta entra separada (efeito de impressao) e o registro treme 1 px a cada 4 frames.
const COR = { azul: "#1f3a93", rosa: "#e94f8a", amarelo: "#f4d35e", papel: "#efe6d2" };
const FONT = '"Bebas Neue", Impact, sans-serif';
const mult = { mixBlendMode: "multiply" } as React.CSSProperties;

export const P: Pincel = {
  passo: 2,
  cores: [COR.amarelo, COR.rosa, COR.amarelo, COR.azul],
  texto: { font: FONT, peso: 400, upper: true, escala: 1.25, fill: (c) => (c === COR.azul ? COR.papel : COR.azul), larg: 22, sombra: { dx: 3, dy: 3, cor: COR.rosa } },
  defs: ({ u }) => (
    <>
      <pattern id="meio" width={u * 1.7} height={u * 1.7} patternUnits="userSpaceOnUse" patternTransform="rotate(18)"><circle cx={u * 0.85} cy={u * 0.85} r={u * 0.55} fill={COR.rosa} /></pattern>
      <radialGradient id="mascara" cx="100%" cy="0%" r="90%"><stop offset="0" stopColor="#fff" /><stop offset="1" stopColor="#000" /></radialGradient>
      <mask id="mm"><rect width="2000" height="3000" fill="url(#mascara)" /></mask>
      <filter id="papelf" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="3" seed="3" /><feColorMatrix type="matrix" values="0 0 0 0 0.35  0 0 0 0 0.25  0 0 0 0 0.1  0 0 0 0.7 -0.2" /></filter>
      <radialGradient id="vg" cx="50%" cy="50%" r="75%"><stop offset="65%" stopColor="#000" stopOpacity="0" /><stop offset="100%" stopColor="#6b4a1a" stopOpacity="0.4" /></radialGradient>
    </>
  ),
  fundo: ({ W, H, u, f }) => (
    <g>
      <rect width={W} height={H} fill={COR.papel} />
      <g style={mult}>
        {Array.from({ length: 18 }, (_, k) => { const a0 = (k / 18) * Math.PI * 2, a1 = ((k + 0.5) / 18) * Math.PI * 2; const R = Math.max(W, H) * 1.2; return k % 2 ? null : <path key={k} d={`M${W / 2},${H * 0.45} L${W / 2 + Math.cos(a0) * R},${H * 0.45 + Math.sin(a0) * R} L${W / 2 + Math.cos(a1) * R},${H * 0.45 + Math.sin(a1) * R}Z`} fill={COR.amarelo} opacity={0.55} transform={`rotate(${f * 0.05} ${W / 2} ${H * 0.45})`} />; })}
        <rect width={W} height={H} fill="url(#meio)" mask="url(#mm)" opacity={0.7} />
      </g>
      <rect width={W} height={H} filter="url(#papelf)" opacity={0.5} />
      <rect width={W} height={H} fill="url(#vg)" />
      <rect x={u * 1.6} y={u * 1.6} width={W - u * 3.2} height={H - u * 3.2} fill="none" stroke={COR.azul} strokeWidth={u * 0.45} />
    </g>
  ),
  // 3 tintas: cor do cartao, contorno azul deslocado 3 frames depois, estrela rosa 6 frames depois
  card: ({ w, h, cor, t, u }) => {
    const reg = Math.floor(t / 4) % 2 ? u * 0.3 : 0;
    return (
      <g>
        <rect x={-w / 2 + u * 0.4 + reg} y={-h / 2 + u * 0.5} width={w} height={h} fill={cor} style={mult} />
        {t >= 3 ? <rect x={-w / 2} y={-h / 2} width={w} height={h} fill="none" stroke={COR.azul} strokeWidth={u * 0.55} style={mult} /> : null}
        {t >= 6 ? <rect x={-w / 2 + u * 1.2} y={-h / 2 + u * 1.2} width={w - u * 2.4} height={h - u * 2.4} fill="none" stroke={COR.azul} strokeWidth={u * 0.2} strokeDasharray={`${u * 0.8} ${u * 0.6}`} opacity={0.7} /> : null}
      </g>
    );
  },
  // carimbo: escala 1,4 -> 1 com giro leve
  entra: (t, { i }) => {
    const q = prog(t, 0, 3);
    const s = 1 + (1 - q) * 0.4;
    return { tx: 0, ty: 0, sx: s, sy: s, rot: (1 - q) * (i % 2 ? 4 : -4), op: t < 0 ? 0 : q > 0 ? 1 : 0.6 };
  },
  conector: ({ a, b, p, u }) => {
    const ang = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
    const L = Math.hypot(b.x - a.x, b.y - a.y) * p;
    return (
      <g transform={`translate(${a.x} ${a.y}) rotate(${ang})`} style={mult}>
        {Array.from({ length: Math.max(1, Math.floor(L / (u * 2.6))) }, (_, k) => <path key={k} d={`M${k * u * 2.6},${-u * 1.3} L${k * u * 2.6 + u * 1.8},0 L${k * u * 2.6},${u * 1.3}Z`} fill={COR.rosa} />)}
      </g>
    );
  },
  decorTitulo: ({ f, W, cy, r, u }) => {
    const q = prog(f, 0, 4);
    return (
      <g style={mult} opacity={q}>
        <rect x={-u} y={cy - r * 1.0} width={W + u * 2} height={u * 2.2} fill={COR.azul} />
        <rect x={-u} y={cy + r * 0.98} width={W + u * 2} height={u * 2.2} fill={COR.azul} />
        <path d={`M${W / 2},${cy - r * 1.55} l${u * 1.3},${u * 3.4} l${u * 3.6},0 l${-u * 2.9},${u * 2.2} l${u * 1.1},${u * 3.5} l${-u * 3.1},${-u * 2.1} l${-u * 3.1},${u * 2.1} l${u * 1.1},${-u * 3.5} l${-u * 2.9},${-u * 2.2} l${u * 3.6},0Z`} fill={COR.rosa} />
      </g>
    );
  },
  decorNumero: ({ f, cx, cy, r, u }) => {
    const q = prog(f, 0, 4);
    return (
      <g style={mult} opacity={q}>
        <circle cx={cx + u * 0.8} cy={cy + u * 0.9} r={r * 0.8} fill={COR.rosa} />
        <circle cx={cx} cy={cy} r={r * 0.8} fill="none" stroke={COR.azul} strokeWidth={u * 0.7} />
        <circle cx={cx} cy={cy} r={r * 0.68} fill="none" stroke={COR.azul} strokeWidth={u * 0.2} strokeDasharray={`${u} ${u * 0.7}`} />
      </g>
    );
  },
  selo: ({ f, cx, cy, u }) => {
    const t = f - 22;
    if (t < 0) return null;
    const q = prog(t, 0, 3);
    return (
      <g transform={`translate(${cx} ${cy}) rotate(-12) scale(${1 + (1 - q) * 0.5})`} style={mult}>
        <rect x={-u * 12} y={-u * 3.6} width={u * 24} height={u * 7.2} fill="none" stroke={COR.rosa} strokeWidth={u * 0.8} />
        <text y={u * 2.4} textAnchor="middle" fontFamily={FONT} fontSize={u * 7} fill={COR.rosa}>APROVADO</text>
      </g>
    );
  },
  tremor: ({ f }) => ({ x: Math.floor(f / 4) % 2 ? 1 : 0, y: 0 }),
};

export const cartazAntigo: EstiloDef = {
  id: "cartaz-antigo",
  nome: "Cartaz antigo",
  Scene: criarScene(P),
  logo: "dark",
  tema: { font: FONT, peso: 400, upper: true, escala: 1.2, texto: COR.azul, acento: COR.rosa, painelBg: COR.papel, painelTexto: COR.azul, borda: `4px solid ${COR.azul}`, raio: 0, sombra: `6px 6px 0 ${COR.rosa}` },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "impact", item: "tick" },
  contador: true,
  legenda: { font: FONT, color: COR.azul, accent: COR.rosa, bg: COR.amarelo, border: `3px solid ${COR.azul}`, radius: 0, upper: true, size: 1.15 },
};
