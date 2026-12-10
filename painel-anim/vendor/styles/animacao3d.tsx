import React from "react";
import type { EstiloDef } from "../types";
import { prog } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Animacao 3D estilizada, sem WebGL: falso 3D em SVG (gradientes radiais, extrusao, luz de contorno, sombra de contato,
// fundo desfocado). Servidor sem GPU renderiza igual. Para 3D real onde ha GPU, veja references/catalogo-estilos.md.
const COR = { rosa: "#FF8FB1", celeste: "#7BC8F6", amarelo: "#FFD166", menta: "#8EE3A1", lilas: "#B79CFF", tinta: "#3b2a5a" };
const FONT = "Inter, sans-serif";
const escurece = (hex: string, k: number) => { const n = parseInt(hex.slice(1), 16); const c = (v: number) => Math.max(0, Math.min(255, Math.round(v * k))); return `rgb(${c((n >> 16) & 255)},${c((n >> 8) & 255)},${c(n & 255)})`; };
const Esfera: React.FC<{ x: number; y: number; r: number; cor: string; id: string }> = ({ x, y, r, cor, id }) => (
  <g>
    <defs><radialGradient id={id} cx="35%" cy="30%" r="75%"><stop offset="0" stopColor="#fff" stopOpacity="0.95" /><stop offset="0.25" stopColor={cor} /><stop offset="1" stopColor={escurece(cor, 0.6)} /></radialGradient></defs>
    <ellipse cx={x} cy={y + r * 1.25} rx={r * 0.9} ry={r * 0.2} fill="#3b2a5a" opacity={0.22} filter="url(#borra2)" />
    <circle cx={x} cy={y} r={r} fill={`url(#${id})`} />
    <circle cx={x} cy={y} r={r} fill="none" stroke="#fff" strokeOpacity={0.55} strokeWidth={r * 0.05} strokeDasharray={`${r * 1.6} ${r * 8}`} transform={`rotate(-150 ${x} ${y})`} />
  </g>
);

export const P: Pincel = {
  passo: 1,
  cores: [COR.rosa, COR.celeste, COR.amarelo, COR.menta, COR.lilas],
  texto: { font: FONT, peso: 900, fill: COR.tinta, larg: 22, sombra: { dx: 0, dy: 3, cor: "rgba(255,255,255,.55)" } },
  defs: () => (
    <>
      <linearGradient id="bg3" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stopColor="#ffd9ec" /><stop offset="0.5" stopColor="#d7e8ff" /><stop offset="1" stopColor="#fff1d2" /></linearGradient>
      <filter id="borra"><feGaussianBlur stdDeviation="9" /></filter>
      <filter id="borra2"><feGaussianBlur stdDeviation="7" /></filter>
      <linearGradient id="brilho" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#fff" stopOpacity="0.9" /><stop offset="0.5" stopColor="#fff" stopOpacity="0" /></linearGradient>
    </>
  ),
  fundo: ({ W, H, f, u }) => (
    <g>
      <rect width={W} height={H} fill="url(#bg3)" />
      {Array.from({ length: 9 }, (_, k) => {
        const cor = [COR.rosa, COR.celeste, COR.amarelo, COR.lilas, COR.menta][k % 5];
        const x = ((k * 197 + f * (0.25 + (k % 3) * 0.2)) % (W + 200)) - 100;
        const y = ((k * 331) % H) + Math.sin(f * 0.03 + k) * u * 2;
        return <circle key={k} cx={x} cy={y} r={u * (4 + (k % 4) * 2.2)} fill={cor} opacity={0.45} filter="url(#borra)" />;
      })}
    </g>
  ),
  card: ({ w, h, cor, u, i, f }) => {
    const r = Math.min(h / 2, u * 4.4);
    const id = `g3${i}${Math.round(w)}`;
    const flut = Math.sin(f * 0.07 + i * 1.7) * u * 0.4;
    return (
      <g transform={`translate(0 ${flut})`}>
        <defs><radialGradient id={id} cx="28%" cy="20%" r="90%"><stop offset="0" stopColor="#fff" stopOpacity="0.85" /><stop offset="0.3" stopColor={cor} /><stop offset="1" stopColor={escurece(cor, 0.72)} /></radialGradient></defs>
        <ellipse cx={0} cy={h / 2 + u * 2.2 - flut} rx={w * 0.42} ry={u * 1.3} fill="#3b2a5a" opacity={0.2} filter="url(#borra2)" />
        <rect x={-w / 2} y={-h / 2 + u * 1.1} width={w} height={h} rx={r} fill={escurece(cor, 0.62)} />
        <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={r} fill={`url(#${id})`} />
        <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={r} fill="none" stroke="url(#brilho)" strokeWidth={u * 0.5} />
        <ellipse cx={-w * 0.26} cy={-h * 0.33} rx={w * 0.2} ry={h * 0.1} fill="#fff" opacity={0.4} />
      </g>
    );
  },
  entra: (t) => {
    const s = t <= 0 ? 0 : 1 - Math.exp(-t / 4) * Math.cos(t * 0.5);
    const sq = Math.max(0, 1 - s) * 0.18;
    return { tx: 0, ty: 0, sx: Math.max(0.01, s * (1 + sq)), sy: Math.max(0.01, s * (1 - sq)), rot: 0, op: t < 0 ? 0 : 1 };
  },
  conector: ({ a, b, p, u }) => {
    const x = a.x + (b.x - a.x) * p, y = a.y + (b.y - a.y) * p;
    return (
      <g>
        <line x1={a.x} y1={a.y + u} x2={x} y2={y + u} stroke="#3b2a5a" strokeOpacity={0.18} strokeWidth={u * 1.8} strokeLinecap="round" filter="url(#borra2)" />
        <line x1={a.x} y1={a.y} x2={x} y2={y} stroke={COR.lilas} strokeWidth={u * 1.6} strokeLinecap="round" />
        <line x1={a.x - u * 0.3} y1={a.y - u * 0.3} x2={x - u * 0.3} y2={y - u * 0.3} stroke="#fff" strokeOpacity={0.6} strokeWidth={u * 0.35} strokeLinecap="round" />
        {p > 0.9 ? <Esfera x={b.x} y={b.y} r={u * 1.6} cor={COR.rosa} id="pt" /> : null}
      </g>
    );
  },
  decorTitulo: ({ f, W, u, H }) => (
    <g>
      <Esfera x={W * 0.2} y={H * 0.2 + Math.sin(f * 0.06) * u * 2} r={u * 6} cor={COR.rosa} id="e1" />
      <Esfera x={W * 0.82} y={H * 0.27 + Math.sin(f * 0.05 + 1) * u * 2} r={u * 4.2} cor={COR.celeste} id="e2" />
      <Esfera x={W * 0.7} y={H * 0.7 + Math.sin(f * 0.07 + 2) * u * 2} r={u * 5} cor={COR.amarelo} id="e3" />
    </g>
  ),
  // titulo com extrusao (varias copias deslocadas) e brilho
  titulo: ({ f, linhas, tS, cx, y, u }) => (
    <g>
      {linhas.map((l, i) => {
        const t = f - (3 + i * 4);
        if (t < 0) return null;
        const s = 1 - Math.exp(-t / 3.5) * Math.cos(t * 0.5);
        const yy = y + (i - (linhas.length - 1) / 2) * tS * 1.05;
        return (
          <g key={i} transform={`translate(${cx} ${yy}) scale(${Math.max(0.01, s)})`}>
            {Array.from({ length: 9 }, (_, k) => <text key={k} x={k * u * 0.14} y={tS * 0.35 + k * u * 0.22} textAnchor="middle" fontFamily={FONT} fontWeight={900} fontSize={tS} fill={escurece(COR.lilas, 0.55)}>{l}</text>)}
            <text x={0} y={tS * 0.35} textAnchor="middle" fontFamily={FONT} fontWeight={900} fontSize={tS} fill="#ffffff" stroke={COR.lilas} strokeWidth={tS * 0.05} paintOrder="stroke">{l}</text>
          </g>
        );
      })}
    </g>
  ),
  decorNumero: ({ f, cx, cy, r }) => <Esfera x={cx} y={cy + Math.sin(f * 0.06) * 8} r={r * 0.82 * prog(f, 0, 12, (x) => 1 - Math.pow(1 - x, 3))} cor={COR.lilas} id="en" />,
  selo: ({ f, cx, cy, u }) => <Esfera x={cx} y={cy + Math.sin(f * 0.08) * u} r={u * 4} cor={COR.rosa} id="es" />,
};

export const animacao3d: EstiloDef = {
  id: "animacao-3d",
  nome: "Animação em 3D",
  Scene: criarScene(P),
  logo: "dark",
  tema: { font: FONT, peso: 900, texto: COR.tinta, acento: COR.lilas, painelBg: "#ffffff", painelTexto: COR.tinta, raio: 40, sombra: `0 14px 0 ${escurece(COR.lilas, 0.6)}, 0 26px 30px rgba(59,42,90,.25)` },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "pop", item: "blip" },
  contador: true,
  legenda: { font: FONT, color: COR.tinta, accent: "#7a4dff", bg: "#ffffff", radius: 30, size: 0.95 },
};
