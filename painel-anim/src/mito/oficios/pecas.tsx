import React from "react";
import { LINHA, OURO, SANS } from "../Palco";
import type { Pt } from "../cinema";

// Peças de cenário usadas por mais de um ofício. Contorno grosso e sombra chapada, como o resto do painel.
export const L = { stroke: LINHA, strokeWidth: 3.5, strokeLinejoin: "round" as const };
export const semente = (k: number) => { const s = Math.sin(k * 91.7) * 43758.5; return s - Math.floor(s); };
export const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);
const CORES = ["#ec4899", "#6366f1", "#14b8a6", "#eab308", "#f43f5e", "#0ea5e9", "#22c55e", "#f97316", "#a855f7"];
export const corDaApp = (a: string) => CORES[Array.from(a).reduce((s, c) => (s * 33 + c.charCodeAt(0)) % 9973, 5) % CORES.length];

export const Ceu: React.FC<{ id: string; cores: [string, string, string]; estrelas?: number; f: number }> = ({ id, cores, estrelas = 0, f }) => (
  <g>
    <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1">{cores.map((c, k) => <stop key={k} offset={k / 2} stopColor={c} />)}</linearGradient></defs>
    <rect x={-300} y={-220} width={1900} height={800} fill={`url(#${id})`} />
    {Array.from({ length: estrelas }, (_, k) => <circle key={k} cx={semente(k) * 1300} cy={semente(k + 40) * 190 - 10} r={k % 4 ? 1.3 : 2.2} fill="#fff" opacity={0.3 + 0.55 * Math.abs(Math.sin(f / 26 + k))} />)}
  </g>
);
export const Nuvem: React.FC<{ x: number; y: number; s?: number; cor?: string; op?: number }> = ({ x, y, s = 1, cor = "#fff", op = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} fill={cor} opacity={op}><ellipse rx={70} ry={18} /><circle cx={-30} cy={-12} r={22} /><circle cx={4} cy={-22} r={28} /><circle cx={36} cy={-10} r={20} /></g>
);
export const Rotulo: React.FC<{ x: number; y: number; texto: string; cor?: string; tam?: number; claro?: boolean }> = ({ x, y, texto, cor = LINHA, tam = 12, claro }) => {
  const w = texto.length * tam * 0.59 + tam * 1.3;
  return <g transform={`translate(${x} ${y})`}><rect x={-w / 2} y={-tam * 0.85} width={w} height={tam * 1.65} rx={4} fill={claro ? cor : "#fffaf0"} stroke={LINHA} strokeWidth={2} /><text y={tam * 0.36} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={tam} stroke="none" fill={claro ? "#fff" : cor}>{texto}</text></g>;
};
export const Coluna: React.FC<{ x: number; y: number; h: number; w?: number; cor?: string }> = ({ x, y, h, w = 34, cor = "#efe6d6" }) => (
  <g {...L}><rect x={x - w / 2} y={y - h} width={w} height={h} fill={cor} /><rect x={x + w * 0.16} y={y - h + 2} width={w * 0.31} height={h - 4} fill="#000" opacity={0.13} stroke="none" />{[-0.25, 0, 0.25].map((d) => <line key={d} x1={x + w * d} x2={x + w * d} y1={y - h + 6} y2={y - 4} stroke="#000" strokeOpacity={0.2} strokeWidth={2.4} />)}
    <rect x={x - w * 0.7} y={y - h - 10} width={w * 1.4} height={12} fill={cor} /><rect x={x - w * 0.66} y={y - 6} width={w * 1.32} height={9} fill={cor} /></g>
);
/** Templo pequeno (origem no meio da base). */
export const Templo: React.FC<{ x: number; y: number; s?: number; cor: string; aceso?: boolean; f: number }> = ({ x, y, s = 1, cor, aceso = true, f }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} {...L}>
    <rect x={-46} y={-62} width={92} height={56} fill={aceso ? "#fbbf24" : "#1f2937"} /><rect x={-11} y={-40} width={22} height={34} fill={aceso ? "#7c2d12" : "#0b0f19"} />
    {[-38, -20, 20, 38].map((d) => <rect key={d} x={d - 5} y={-62} width={10} height={56} fill="#efe6d6" strokeWidth={2.6} />)}
    <polygon points="-58,-62 0,-96 58,-62" fill={cor} /><circle cy={-74} r={7 + (aceso ? Math.sin(f / 9) : 0)} fill={aceso ? "#fef9c3" : "#475569"} strokeWidth={2.4} /><rect x={-56} y={-8} width={112} height={10} fill="#efe6d6" />
  </g>
);
export const Papiro: React.FC<{ x?: number; y?: number; giro?: number; s?: number; texto?: string; cor?: string }> = ({ x = 0, y = 0, giro = 0, s = 1, texto, cor = "#b3243f" }) => (
  <g transform={`translate(${x} ${y}) rotate(${giro}) scale(${s})`} {...L} strokeWidth={2.6}>
    <rect x={-30} y={-20} width={60} height={40} fill="#f4e2b4" />{texto ? <text y={4.5} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={Math.min(12, 50 / (texto.length * 0.62))} fill={LINHA} stroke="none">{texto}</text> : [-9, 0, 9].map((q) => <line key={q} x1={-20} x2={q ? 18 : 10} y1={q} y2={q} stroke="#a27c3c" strokeWidth={2.4} />)}
    {[-1, 1].map((d) => <rect key={d} x={d * 32 - 5} y={-25} width={10} height={50} rx={5} fill="#cfa860" />)}<circle cx={20} cy={14} r={6} fill={cor} strokeWidth={2} />
  </g>
);
/** Ânfora com nível de verdade (0..1); acima de 0,92 transborda. */
export const Anfora: React.FC<{ x: number; y: number; s?: number; nivel: number; cor: string; f: number; id: string; treme?: number }> = ({ x, y, s = 1, nivel, cor, f, id, treme = 0 }) => {
  const corpo = "M-20,-150 H20 L17,-122 Q62,-104 58,-58 Q50,-16 18,0 H-18 Q-50,-16 -58,-58 Q-62,-104 -17,-122 Z", topo = -8 - Math.min(1, nivel) * 126;
  return (
    <g transform={`translate(${x + Math.sin(f * 1.6) * 3 * treme} ${y}) scale(${s}) rotate(${Math.sin(f / 2.2) * 2.4 * treme})`} {...L}>
      <path d="M-20,-140 q-40,2 -33,48 M20,-140 q40,2 33,48" fill="none" strokeWidth={13} /><path d="M-20,-140 q-40,2 -33,48 M20,-140 q40,2 33,48" fill="none" stroke="#c2622d" strokeWidth={6.5} />
      <path d={corpo} fill="#e9a06b" /><clipPath id={id}><path d={corpo} /></clipPath>
      <g clipPath={`url(#${id})`}><path d={`M-70,10 V${topo} Q-35,${topo + Math.sin(f / 8) * 5} 0,${topo} T70,${topo} V10 Z`} fill={cor} stroke="none" /><rect x={22} y={-124} width={44} height={126} fill="#000" opacity={0.14} stroke="none" /></g>
      <path d={corpo} fill="none" /><path d="M-26,-158 H26 V-147 H-26 Z" fill="#c2622d" /><path d="M-57,-78 H57" stroke={LINHA} strokeWidth={5} strokeDasharray="8 5" fill="none" />
      {nivel > 0.92 ? [-1, 1].map((d) => { const q = (f % 26) / 26; return <g key={d} stroke="none" fill={cor}><path d={`M${d * 24},-156 Q${d * 44},-150 ${d * 42},${-120 + q * 30} L${d * 34},${-120 + q * 30} Q${d * 36},-142 ${d * 20},-148 Z`} /><circle cx={d * 39} cy={-100 + q * 96} r={5 * (1 - q * 0.4)} /></g>; }) : null}
    </g>
  );
};
export const Chamas: React.FC<{ f: number; s?: number; k?: number }> = ({ f, s = 1, k = 0 }) => (
  <g transform={`scale(${s})`}>{["#dc2626", "#f97316", "#fbbf24", "#fef9c3"].map((c, j) => { const w = 24 - j * 5.6, h = (64 - j * 14) * (1 + 0.1 * Math.sin(f / 2.7 + j + k)), b = Math.sin(f / 4 + j * 0.8 + k) * w * 0.5; return <path key={j} d={`M0,3 C${w * 1.2},0 ${w},${-h * 0.45} ${b},${-h} C${-w * 0.5},${-h * 0.6} ${-w * 1.3},${-h * 0.2} 0,3 Z`} fill={c} />; })}</g>
);
/** Rocha que racha ao meio conforme `quebra` 0..1. */
export const Rocha: React.FC<{ p: Pt; s?: number; quebra?: number; giro?: number; texto?: string; cor?: string }> = ({ p, s = 1, quebra = 0, giro = 0, texto, cor = "#8b8f9c" }) => (
  <g transform={`translate(${p.x} ${p.y}) scale(${s})`} {...L}>
    {[-1, 1].map((d) => <g key={d} transform={`translate(${d * quebra * 46} ${quebra * 16}) rotate(${giro + d * quebra * 38})`}><path d={d < 0 ? "M0,-40 L-24,-34 L-42,-8 L-36,22 L-12,38 L0,36 L-7,18 L6,2 L-6,-16 Z" : "M0,-40 L26,-30 L42,-4 L34,26 L10,40 L0,36 L-7,18 L6,2 L-6,-16 Z"} fill={cor} /><path d={d < 0 ? "M-26,-22 l-8,14" : "M14,-26 l12,8"} stroke="#d4d7df" strokeWidth={4} fill="none" strokeLinecap="round" /></g>)}
    {texto && quebra < 0.3 ? <Rotulo x={0} y={2} texto={texto} tam={13} /> : null}
  </g>
);
export const Interroga: React.FC<{ p: Pt; f: number; sinal?: string; cor?: string }> = ({ p, f, sinal = "!", cor = "#dc2626" }) => (
  <g transform={`translate(${p.x} ${p.y + Math.sin(f / 5) * 4})`}><path d="M0,20 L-9,8 H9 Z" fill={cor} {...L} strokeWidth={2.6} /><circle cy={-5} r={16} fill={cor} {...L} strokeWidth={3} /><text y={2} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={20} stroke="none" fill="#fff">{sinal}</text></g>
);
export { OURO };
