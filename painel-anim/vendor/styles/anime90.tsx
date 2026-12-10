import React from "react";
import type { EstiloDef } from "../types";
import { prog, rng } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Anime anos 90: ceu pintado, nuvens volumosas em dois tons, cel shading, graos de filme, linhas de velocidade,
// paineis em corte diagonal, zoom de impacto e brilho em estrela de 4 pontas. "Animacao em dois" (12 fps).
const COR = { amarelo: "#FFE14D", azul: "#14183c", ciano: "#58d6ff", rosa: "#ff5fa2", branco: "#ffffff" };
const FONT = '"M PLUS Rounded 1c", "Baloo 2", sans-serif';

const Estrela: React.FC<{ x: number; y: number; r: number; o?: number }> = ({ x, y, r, o = 1 }) => (
  <path d={`M${x},${y - r} Q${x},${y} ${x + r * 0.28},${y} Q${x},${y} ${x},${y + r} Q${x},${y} ${x - r * 0.28},${y} Q${x},${y} ${x},${y - r}Z M${x - r},${y} Q${x},${y} ${x},${y - r * 0.28} Q${x},${y} ${x + r},${y} Q${x},${y} ${x},${y + r * 0.28} Q${x},${y} ${x - r},${y}Z`} fill="#fff" opacity={o} />
);
const Nuvem: React.FC<{ x: number; y: number; s: number }> = ({ x, y, s }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <g fill="#b7c7ec"><circle cx={-60} cy={14} r={46} /><circle cx={10} cy={4} r={64} /><circle cx={80} cy={16} r={48} /><rect x={-100} y={20} width={230} height={44} rx={22} /></g>
    <g fill="#ffffff"><circle cx={-62} cy={2} r={42} /><circle cx={8} cy={-14} r={60} /><circle cx={78} cy={2} r={44} /><rect x={-100} y={4} width={228} height={40} rx={20} /></g>
    <g fill="#fff6ea"><circle cx={-4} cy={-34} r={30} opacity={0.9} /></g>
  </g>
);

export const P: Pincel = {
  passo: 2,
  cores: [COR.azul],
  texto: { font: FONT, peso: 800, fill: "#ffffff", stroke: "#0b0d24", sw: 0.12, sombra: { dx: 3, dy: 4, cor: "#0b0d24" }, larg: 18 },
  defs: ({ f }) => (
    <>
      <linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1b3a8a" /><stop offset="0.45" stopColor="#4aa0e6" /><stop offset="0.8" stopColor="#bfe3ff" /><stop offset="1" stopColor="#ffd9ad" /></linearGradient>
      <radialGradient id="sol" cx="50%" cy="78%" r="55%"><stop offset="0" stopColor="#fff3c9" stopOpacity="0.9" /><stop offset="1" stopColor="#fff3c9" stopOpacity="0" /></radialGradient>
      <radialGradient id="vinh" cx="50%" cy="50%" r="75%"><stop offset="60%" stopColor="#000" stopOpacity="0" /><stop offset="100%" stopColor="#0a0a24" stopOpacity="0.5" /></radialGradient>
      <filter id="graos" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={Math.floor(f / 2) % 40} /><feColorMatrix type="saturate" values="0" /></filter>
      <linearGradient id="painel" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#1b2160" stopOpacity="0.95" /><stop offset="1" stopColor="#0e1138" stopOpacity="0.9" /></linearGradient>
    </>
  ),
  fundo: ({ W, H, f, u, seed }) => {
    const rr = rng(seed);
    const linhas = Array.from({ length: 26 }, (_, i) => { const a = rr() * Math.PI * 2; return <line key={i} x1={W / 2 + Math.cos(a) * W * 0.55} y1={H * 0.45 + Math.sin(a) * H * 0.4} x2={W / 2 + Math.cos(a) * W * 1.1} y2={H * 0.45 + Math.sin(a) * H * 1.1} stroke="#fff" strokeOpacity={0.16} strokeWidth={u * (0.2 + rr() * 0.5)} />; });
    return (
      <g>
        <rect width={W} height={H} fill="url(#ceu)" />
        <rect width={W} height={H} fill="url(#sol)" />
        {[[0.15, 0.78, 1.3, 0.35], [0.7, 0.86, 1.6, 0.5], [0.45, 0.66, 1.0, 0.25], [0.9, 0.7, 1.2, 0.3]].map(([x, y, s, v], k) => (
          <Nuvem key={k} x={(((x as number) * W - f * (v as number) * 1.6) % (W * 1.4) + W * 1.4) % (W * 1.4) - W * 0.2} y={(y as number) * H} s={(s as number) * (W / 1080)} />
        ))}
        {linhas}
      </g>
    );
  },
  frente: ({ W, H, u, f }) => (
    <g>
      <rect width={W} height={H} fill="url(#vinh)" />
      <rect width={W} height={H} filter="url(#graos)" opacity={0.16} style={{ mixBlendMode: "overlay" }} />
      <Estrela x={W * 0.86} y={H * 0.16 + Math.sin(f * 0.1) * u} r={u * 3.2} o={0.9} />
      <Estrela x={W * 0.1} y={H * 0.34} r={u * 1.8} o={0.7} />
    </g>
  ),
  card: ({ w, h, u }) => {
    const k = h * 0.22;
    return (
      <g>
        <path d={`M${-w / 2 + k},${-h / 2} L${w / 2},${-h / 2} L${w / 2 - k},${h / 2} L${-w / 2},${h / 2}Z`} fill="url(#painel)" stroke="#fff" strokeWidth={u * 0.4} strokeLinejoin="round" />
        <path d={`M${-w / 2 + k},${-h / 2} L${-w / 2 + k + u * 2.2},${-h / 2} L${-w / 2 + u * 2.2},${h / 2} L${-w / 2},${h / 2}Z`} fill={COR.amarelo} />
        <path d={`M${-w / 2 + k * 1.2},${-h / 2 + u * 0.7} L${w / 2 - u * 0.7},${-h / 2 + u * 0.7}`} stroke="#fff" strokeOpacity={0.35} strokeWidth={u * 0.3} />
      </g>
    );
  },
  // corte diagonal: entra deslizando em diagonal; no numero, zoom de impacto
  entra: (t, { w, h, i }) => {
    const q = prog(t, 0, 5);
    if (w > 700 && h > 150 && i === 1) { const z = 1 + Math.max(0, 1 - t / 4) * 0.9; return { tx: 0, ty: 0, sx: z, sy: z, rot: 0, op: t < 0 ? 0 : 1 }; }
    return { tx: -(1 - q) * w * 0.7, ty: (1 - q) * h * 0.4, sx: 1, sy: 1, rot: 0, op: t < 0 ? 0 : 1 };
  },
  conector: ({ a, b, p, u }) => {
    const x = a.x + (b.x - a.x) * p, y = a.y + (b.y - a.y) * p;
    const ang = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
    return (
      <g>
        <line x1={a.x} y1={a.y} x2={x} y2={y} stroke="#fff" strokeWidth={u * 1.4} strokeLinecap="round" opacity={0.35} />
        <line x1={a.x} y1={a.y} x2={x} y2={y} stroke={COR.amarelo} strokeWidth={u * 0.7} strokeLinecap="round" />
        <path d={`M0,${-u * 1.8} L${u * 3},0 L0,${u * 1.8}Z`} transform={`translate(${x} ${y}) rotate(${ang})`} fill={COR.amarelo} stroke="#0b0d24" strokeWidth={u * 0.3} />
      </g>
    );
  },
  decorTitulo: ({ f, W, cy, u, r }) => {
    const q = prog(f, 0, 6);
    return (
      <g opacity={q}>
        <g transform={`rotate(-7 ${W / 2} ${cy})`}>
          <rect x={-W * 0.1} y={cy - r * 0.62} width={W * 1.2 * q} height={r * 1.24} fill={COR.amarelo} stroke="#0b0d24" strokeWidth={u * 0.7} />
          <rect x={-W * 0.1} y={cy - r * 0.62 + u * 1.2} width={W * 1.2 * q} height={u * 0.6} fill="#fff" opacity={0.6} />
        </g>
      </g>
    );
  },
  titulo: ({ f, linhas, tS, cx, y, u }) => (
    <g>
      {linhas.map((l, i) => {
        const t = f - (4 + i * 3);
        if (t < 0) return null;
        const q = prog(t, 0, 4);
        const z = 1 + Math.max(0, 1 - t / 4) * 0.5;
        return (
          <g key={i} transform={`translate(${cx - (1 - q) * u * 20} ${y + (i - (linhas.length - 1) / 2) * tS * 1.02}) scale(${z})`} opacity={q}>
            <text x={u * 0.6} y={tS * 0.35 + u * 0.7} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={tS} fill="#0b0d24" stroke="#0b0d24" strokeWidth={tS * 0.2} strokeLinejoin="round">{l}</text>
            <text x={0} y={tS * 0.35} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={tS} fill="#ffffff" stroke="#0b0d24" strokeWidth={tS * 0.1} strokeLinejoin="round" paintOrder="stroke">{l}</text>
          </g>
        );
      })}
    </g>
  ),
  decorNumero: ({ f, cx, cy, r, u }) => {
    const q = prog(f, 0, 4);
    const rr = rng(7);
    return (
      <g opacity={q}>
        {Array.from({ length: 34 }, (_, i) => { const a = (i / 34) * Math.PI * 2 + rr() * 0.1; return <line key={i} x1={cx + Math.cos(a) * r * 0.75} y1={cy + Math.sin(a) * r * 0.75} x2={cx + Math.cos(a) * r * (1.5 + rr() * 0.5)} y2={cy + Math.sin(a) * r * (1.5 + rr() * 0.5)} stroke="#fff" strokeWidth={u * (0.3 + rr() * 0.6)} opacity={0.8} />; })}
        <circle cx={cx} cy={cy} r={r * 0.72} fill={COR.rosa} opacity={0.85} stroke="#0b0d24" strokeWidth={u * 0.6} />
        <Estrela x={cx + r * 0.62} y={cy - r * 0.6} r={u * 4} />
      </g>
    );
  },
  tremor: ({ f }) => (f < 6 ? { x: Math.sin(f * 4) * 5, y: Math.cos(f * 5) * 4 } : { x: 0, y: 0 }),
  selo: ({ f, cx, cy, u }) => <Estrela x={cx} y={cy} r={u * (3 + Math.max(0, Math.sin(f * 0.2)) * 1.2)} />,
};

export const anime90: EstiloDef = {
  id: "anime-90",
  nome: "Anime dos anos 90",
  Scene: criarScene(P),
  logo: "light",
  tema: { font: FONT, peso: 800, texto: "#ffffff", acento: COR.amarelo, painelBg: "rgba(20,24,60,.88)", painelTexto: "#ffffff", borda: "3px solid #ffffff", raio: 6, textShadow: "0 0 6px #0b0d24, 2px 3px 0 #0b0d24", passo: 2 },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "whoosh", item: "shimmer" },
  contador: true,
  legenda: { font: FONT, color: "#ffffff", accent: COR.amarelo, bg: "rgba(11,13,36,.78)", border: "3px solid #ffffff", radius: 6, size: 0.95 },
};
void prog;
