import React from "react";
import type { EstiloDef } from "../types";
import { prog } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Maquete em miniatura: diorama de feltro e papelao sobre mesa de madeira, fotografado de perto (tilt-shift).
// Elementos entram "colocados a mao" (12 fps), ligados por barbante.
const COR = { feltro: "#5E9E6E", papelao: "#E8C07D", creme: "#F3E9D2", vermelho: "#D7263D", marrom: "#3b2f2f", madeira: "#8a5a34" };
const FONT = "Fredoka, sans-serif";

const Casa: React.FC<{ x: number; y: number; s: number; cor: string; telhado: string }> = ({ x, y, s, cor, telhado }) => (
  <g transform={`translate(${x} ${y})`}>
    <ellipse cx={s * 0.15} cy={s * 0.55} rx={s * 0.8} ry={s * 0.14} fill="#000" opacity={0.25} filter="url(#borraM)" />
    <rect x={-s * 0.55} y={-s * 0.2} width={s * 1.1} height={s * 0.75} fill={cor} filter="url(#feltro)" />
    <path d={`M${-s * 0.7},${-s * 0.2} L0,${-s * 0.85} L${s * 0.7},${-s * 0.2}Z`} fill={telhado} filter="url(#feltro)" />
    <rect x={-s * 0.12} y={s * 0.15} width={s * 0.24} height={s * 0.4} fill={COR.marrom} opacity={0.8} />
  </g>
);
const Algodao: React.FC<{ x: number; y: number; s: number }> = ({ x, y, s }) => (
  <g transform={`translate(${x} ${y})`} filter="url(#borraL)">{[[-1.2, 0.2, 0.9], [0, -0.3, 1.2], [1.3, 0.15, 0.95], [0.1, 0.45, 0.9]].map(([a, b, r], k) => <circle key={k} cx={a * s} cy={b * s} r={r * s} fill="#fff" />)}</g>
);

export const P: Pincel = {
  passo: 2.5,
  cores: [COR.papelao, COR.creme, COR.papelao, COR.creme],
  texto: { font: FONT, peso: 700, fill: COR.marrom, larg: 22 },
  defs: () => (
    <>
      <filter id="feltro" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency="1.2" numOctaves="2" seed="11" result="n" /><feDisplacementMap in="SourceGraphic" in2="n" scale="3" result="d" /><feComposite in="n" in2="d" operator="in" result="x" /><feBlend in="d" in2="x" mode="multiply" /></filter>
      <filter id="borraM"><feGaussianBlur stdDeviation="6" /></filter>
      <filter id="borraL"><feGaussianBlur stdDeviation="1.6" /></filter>
      <filter id="borraT"><feGaussianBlur stdDeviation="11" /></filter>
      <linearGradient id="mesa" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6e4425" /><stop offset="0.5" stopColor="#9a6a3e" /><stop offset="1" stopColor="#6e4425" /></linearGradient>
      <pattern id="veios" width="400" height="26" patternUnits="userSpaceOnUse"><path d="M0,10 Q100,4 200,12 T400,9" stroke="#4d2d14" strokeOpacity="0.35" strokeWidth="2" fill="none" /><path d="M0,21 Q120,17 240,23 T400,20" stroke="#c99a68" strokeOpacity="0.25" strokeWidth="1.5" fill="none" /></pattern>
      <pattern id="ondas" width="14" height="14" patternUnits="userSpaceOnUse"><path d="M0,3 H14 M0,10 H14" stroke="#b78a4a" strokeOpacity="0.45" strokeWidth="2" /></pattern>
      <linearGradient id="haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6e4425" stopOpacity="0.85" /><stop offset="0.14" stopColor="#6e4425" stopOpacity="0" /><stop offset="0.86" stopColor="#6e4425" stopOpacity="0" /><stop offset="1" stopColor="#6e4425" stopOpacity="0.85" /></linearGradient>
    </>
  ),
  fundo: ({ W, H, u, f }) => {
    const pan = Math.sin(f * 0.012) * u * 1.5; // travelling lateral curto
    return (
      <g>
        <g filter="url(#borraT)"><rect width={W} height={H} fill="url(#mesa)" /><rect width={W} height={H} fill="url(#veios)" /></g>
        <g transform={`translate(${pan} 0)`}>
          <rect x={u * 3 + 10} y={H * 0.045 + 24} width={W - u * 6} height={H * 0.91} rx={u * 2.2} fill="#000" opacity={0.38} filter="url(#borraM)" />
          <rect x={u * 3} y={H * 0.045} width={W - u * 6} height={H * 0.91} rx={u * 2.2} fill={COR.feltro} filter="url(#feltro)" />
          <rect x={u * 3} y={H * 0.045} width={W - u * 6} height={H * 0.91} rx={u * 2.2} fill="none" stroke="#3f7a50" strokeWidth={u * 0.5} opacity={0.6} />
          <Algodao x={W * 0.17} y={H * 0.1} s={u * 2.4} />
          <Algodao x={W * 0.84} y={H * 0.15} s={u * 2} />
        </g>
      </g>
    );
  },
  frente: ({ W, H }) => <rect width={W} height={H} fill="url(#haze)" />,
  card: ({ w, h, cor, u, i }) => (
    <g>
      <rect x={-w / 2 + u * 0.9} y={-h / 2 + u * 1.2} width={w} height={h} rx={u * 0.9} fill="#000" opacity={0.3} filter="url(#borraL)" />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={u * 0.9} fill={cor} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={u * 0.9} fill="url(#ondas)" opacity={cor === COR.papelao ? 0.8 : 0.25} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={u * 0.9} fill="none" stroke="#6b4a1f" strokeOpacity={0.5} strokeWidth={u * 0.25} />
      <circle cx={i % 2 ? -w * 0.42 : w * 0.42} cy={-h / 2 + u * 0.2} r={u * 0.95} fill={COR.vermelho} />
      <circle cx={(i % 2 ? -w * 0.42 : w * 0.42) - u * 0.3} cy={-h / 2 - u * 0.1} r={u * 0.3} fill="#fff" opacity={0.7} />
    </g>
  ),
  // colocado a mao: sobe de baixo e assenta
  entra: (t, { u }) => {
    const q = prog(t, 0, 8);
    return { tx: 0, ty: (1 - q) * u * 12, sx: 1, sy: 1, rot: (1 - q) * 3, op: t < 0 ? 0 : 1 };
  },
  conector: ({ a, b, p, u }) => {
    const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 + u * 3;
    return (
      <g>
        <path d={`M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y}`} fill="none" stroke="#000" strokeOpacity={0.25} strokeWidth={u * 0.5} pathLength={1} strokeDasharray={`${p} 1`} transform={`translate(${u * 0.3} ${u * 0.6})`} />
        <path d={`M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y}`} fill="none" stroke="#e9d3a0" strokeWidth={u * 0.45} strokeLinecap="round" pathLength={1} strokeDasharray={`${p} 1`} />
        <circle cx={a.x} cy={a.y} r={u * 0.6} fill="#c7a566" />
      </g>
    );
  },
  decorTitulo: ({ f, W, H, u }) => {
    const q = prog(f, 0, 10);
    return (
      <g transform={`translate(0 ${(1 - q) * u * 10})`} opacity={q}>
        <Casa x={W * 0.2} y={H * 0.72} s={u * 6} cor="#e7b04a" telhado={COR.vermelho} />
        <Casa x={W * 0.52} y={H * 0.75} s={u * 7.2} cor="#f3e9d2" telhado="#3f7ea6" />
        <Casa x={W * 0.82} y={H * 0.71} s={u * 5.6} cor="#d86a54" telhado="#7a4b2a" />
      </g>
    );
  },
  decorNumero: ({ f, cx, cy, r, u }) => {
    const q = prog(f, 0, 8);
    return (
      <g transform={`translate(${cx} ${cy + (1 - q) * u * 10})`}>
        <rect x={-u * 0.9} y={r * 0.35} width={u * 1.8} height={r * 0.75} fill="#a8723c" />
        <rect x={-r * 0.85 + u * 0.8} y={-r * 0.55 + u} width={r * 1.7} height={r * 1.0} rx={u} fill="#000" opacity={0.28} filter="url(#borraL)" />
        <rect x={-r * 0.85} y={-r * 0.55} width={r * 1.7} height={r * 1.0} rx={u} fill={COR.papelao} />
        <rect x={-r * 0.85} y={-r * 0.55} width={r * 1.7} height={r * 1.0} rx={u} fill="url(#ondas)" opacity={0.8} />
      </g>
    );
  },
  selo: ({ f, cx, cy, u }) => (
    <g transform={`translate(${cx} ${cy})`} opacity={prog(f, 20, 8)}>
      <rect x={-u * 0.3} y={-u * 6} width={u * 0.6} height={u * 8} fill="#a8723c" />
      <path d={`M${u * 0.3},${-u * 6} l${u * 5},${u * 1.6} l${-u * 5},${u * 1.6}Z`} fill={COR.vermelho} />
    </g>
  ),
};

export const maquete: EstiloDef = {
  id: "maquete",
  nome: "Maquete em miniatura",
  Scene: criarScene(P),
  logo: "light",
  tema: { font: FONT, peso: 700, texto: COR.creme, acento: "#ffd27a", painelBg: COR.creme, painelTexto: COR.marrom, raio: 10, sombra: "0 14px 24px rgba(0,0,0,.3)", textShadow: "0 3px 6px rgba(0,0,0,.5)", passo: 2 },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "pop", item: "tick" },
  contador: true,
  legenda: { font: FONT, color: COR.marrom, accent: COR.vermelho, bg: COR.creme, border: "3px solid #6b4a1f", radius: 10, size: 0.95 },
};
