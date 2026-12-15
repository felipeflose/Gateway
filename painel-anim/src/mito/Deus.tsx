import React from "react";
import { LINHA, OURO } from "./Palco";

// Os deuses das abas: mesmo traço do Cérbero da Fila de IA (contorno grosso, sombra chapada).
// Origem nos pés (0,0), y para cima negativo, ~230 de altura.

export type Pose = "parado" | "andando" | "tocando" | "erguendo" | "segurando" | "apontando" | "festa" | "sentado";
export type Atributo = "lira" | "tocha" | "balanca" | "globo" | "raio" | "pergaminho"
  | "escudo" | "caduceu" | "compasso" | "lanterna" | "bussola" | "trigo" | "nenhum";
export type Coroa = "louro" | "raios" | "estrelas" | "nenhuma";

export interface DeusProps {
  f: number;
  pose: Pose;
  atributo: Atributo;
  toga: string;
  pele?: string;
  cabelo?: string;
  barba?: boolean;
  coroa?: Coroa;
  olhos?: "abertos" | "fechados" | "susto";
  /** Argos: olhos espalhados pela toga */
  cemOlhos?: boolean;
  /** -1..1: quanto a balança pende para a direita */
  inclina?: number;
  /** 0..1.6: tamanho do fogo da tocha */
  chama?: number;
  /** olha para a esquerda */
  espelhar?: boolean;
}

type Pt = { x: number; y: number };
const OMBRO_D: Pt = { x: 30, y: -150 }, OMBRO_E: Pt = { x: -30, y: -150 };

function maos(pose: Pose, f: number): { d: Pt; e: Pt } {
  const s = Math.sin;
  switch (pose) {
    case "andando": return { d: { x: 24 + s(f / 4) * 14, y: -92 }, e: { x: -24 - s(f / 4) * 14, y: -92 } };
    case "tocando": return { d: { x: 22, y: -122 + s(f / 2) * 9 }, e: { x: -16, y: -124 } };
    case "erguendo": return { d: { x: 34, y: -214 }, e: { x: -34, y: -214 } };
    case "segurando": return { d: { x: 56, y: -136 }, e: { x: -34, y: -94 } };
    case "apontando": return { d: { x: 78, y: -164 + s(f / 6) * 3 }, e: { x: -34, y: -94 } };
    case "festa": return { d: { x: 60, y: -206 + s(f / 3) * 10 }, e: { x: -60, y: -206 + s(f / 3 + 1) * 10 } };
    case "sentado": return { d: { x: 34, y: -70 }, e: { x: -34, y: -70 } };
    default: return { d: { x: 36, y: -96 + s(f / 14) * 2 }, e: { x: -36, y: -96 - s(f / 14) * 2 } };
  }
}

const Chama: React.FC<{ f: number; s: number }> = ({ f, s }) => {
  const cores = ["#ff6a1a", "#ffb020", "#fff3c4"];
  return (
    <g transform={`scale(${s})`}>
      {cores.map((c, k) => {
        const w = 20 - k * 6, h = 54 - k * 14, sway = Math.sin(f / 4 + k) * w * 0.45;
        return <path key={k} d={`M0,0 C${w},${-h * 0.3} ${w * 0.6},${-h * 0.7} ${sway},${-h} C${-w * 0.6},${-h * 0.7} ${-w},${-h * 0.3} 0,0 Z`} fill={c} />;
      })}
    </g>
  );
};

function objeto(a: Atributo, m: { d: Pt; e: Pt }, f: number, inclina: number, chama: number): React.ReactNode {
  switch (a) {
    case "lira": {
      const c = { x: (m.d.x + m.e.x) / 2 - 6, y: m.e.y + 4 };
      return (
        <g transform={`translate(${c.x} ${c.y})`}>
          <path d="M-22,-36 Q-32,8 -10,22 L10,22 Q32,8 22,-36" fill="none" stroke="#c9962a" strokeWidth={7} strokeLinecap="round" />
          <line x1={-25} y1={-28} x2={25} y2={-28} stroke="#8a5a10" strokeWidth={6} strokeLinecap="round" />
          {[-9, -3, 3, 9].map((x) => <line key={x} x1={x} y1={-28} x2={x * 0.9} y2={20} stroke="#fff3c4" strokeWidth={1.8} />)}
        </g>
      );
    }
    case "tocha":
      return (
        <g transform={`translate(${m.d.x} ${m.d.y})`}>
          <polygon points="-6,-6 6,-6 4,46 -4,46" fill="#8a5a10" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          <rect x={-10} y={-14} width={20} height={10} rx={2} fill={OURO} stroke={LINHA} strokeWidth={3} />
          <g transform="translate(0 -14)"><Chama f={f} s={0.4 + chama * 0.7} /></g>
        </g>
      );
    case "balanca": {
      const ang = Math.max(-1, Math.min(1, inclina)) * 16 + Math.sin(f / 18) * 1.5;
      const rad = (ang * Math.PI) / 180, L = 56;
      const pD = { x: Math.cos(rad) * L, y: Math.sin(rad) * L }, pE = { x: -Math.cos(rad) * L, y: -Math.sin(rad) * L };
      const prato = (p: Pt, k: number) => (
        <g key={k}>
          <line x1={p.x} y1={p.y} x2={p.x - 16} y2={p.y + 40} stroke={OURO} strokeWidth={2} />
          <line x1={p.x} y1={p.y} x2={p.x + 16} y2={p.y + 40} stroke={OURO} strokeWidth={2} />
          <path d={`M${p.x - 24},${p.y + 40} Q${p.x},${p.y + 58} ${p.x + 24},${p.y + 40} Z`} fill={OURO} stroke={LINHA} strokeWidth={3} />
        </g>
      );
      return (
        <g transform={`translate(${m.d.x} ${m.d.y - 20})`}>
          <line x1={0} y1={0} x2={0} y2={22} stroke={LINHA} strokeWidth={5} />
          <line x1={pE.x} y1={pE.y} x2={pD.x} y2={pD.y} stroke={LINHA} strokeWidth={8} strokeLinecap="round" />
          <line x1={pE.x} y1={pE.y} x2={pD.x} y2={pD.y} stroke={OURO} strokeWidth={4} strokeLinecap="round" />
          <circle cx={0} cy={0} r={6} fill={OURO} stroke={LINHA} strokeWidth={2.5} />
          {prato(pE, 0)}{prato(pD, 1)}
        </g>
      );
    }
    case "globo":
      return (
        <g transform={`translate(0 ${m.d.y - 40})`}>
          <circle cx={0} cy={0} r={48} fill="#4f8fc0" stroke={LINHA} strokeWidth={4} />
          <path d="M-40,-14 q20,-10 30,4 q14,14 34,-4 M-30,22 q16,-8 30,6" fill="none" stroke="#3f9b5a" strokeWidth={9} strokeLinecap="round" />
          <ellipse cx={0} cy={0} rx={48} ry={16} fill="none" stroke={LINHA} strokeWidth={1.5} opacity={0.5} />
          <ellipse cx={0} cy={0} rx={18 + Math.sin(f / 20) * 12} ry={48} fill="none" stroke={LINHA} strokeWidth={1.5} opacity={0.5} />
          <path d="M-30,-30 A44 44 0 0 1 10,-44" fill="none" stroke="#d9f0ff" strokeWidth={5} strokeLinecap="round" opacity={0.8} />
        </g>
      );
    case "raio":
      return (
        <g transform={`translate(${m.d.x} ${m.d.y}) rotate(${-18 + Math.sin(f / 10) * 4})`}>
          <polygon points="-6,-70 14,-70 2,-30 16,-30 -12,30 -2,-12 -16,-12" fill={OURO} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          {f % 40 < 6 ? <polygon points="-6,-70 14,-70 2,-30 16,-30 -12,30 -2,-12 -16,-12" fill="#fff" opacity={0.6} /> : null}
        </g>
      );
    case "pergaminho":
      return (
        <g transform={`translate(${m.d.x} ${m.d.y - 10})`}>
          <rect x={-8} y={-30} width={46} height={58} fill="#fff1d0" stroke={LINHA} strokeWidth={3} />
          {[0, 1, 2, 3].map((k) => <line key={k} x1={-2} y1={-18 + k * 11} x2={30 - (k % 2) * 8} y2={-18 + k * 11} stroke="#8a7a60" strokeWidth={2} />)}
          <rect x={-14} y={-36} width={58} height={10} rx={5} fill="#c58a4a" stroke={LINHA} strokeWidth={3} />
          <rect x={-14} y={24} width={58} height={10} rx={5} fill="#c58a4a" stroke={LINHA} strokeWidth={3} />
        </g>
      );
    case "escudo": // Égide: o escudo redondo, com ondas de radar saindo dele
      return (
        <g transform={`translate(${m.d.x + 6} ${m.d.y})`}>
          {[0, 1, 2].map((k) => { const t = ((f + k * 20) % 60) / 60; return <circle key={k} r={44 + t * 60} fill="none" stroke="#a855f7" strokeWidth={3} opacity={(1 - t) * 0.7} />; })}
          <circle r={40} fill="#7e3fc2" stroke={LINHA} strokeWidth={4} />
          <circle r={28} fill="#a855f7" stroke={LINHA} strokeWidth={2.5} />
          <circle r={9} fill={OURO} stroke={LINHA} strokeWidth={2} />
          <path d="M-24,-22 A34 34 0 0 1 10,-32" fill="none" stroke="#e9d5ff" strokeWidth={5} strokeLinecap="round" opacity={0.8} />
        </g>
      );
    case "caduceu": // Hermes: bastão com duas serpentes e asas
      return (
        <g transform={`translate(${m.d.x} ${m.d.y})`}>
          <line x1={0} y1={-70} x2={0} y2={46} stroke="#c9962a" strokeWidth={6} strokeLinecap="round" />
          {[-1, 1].map((d) => <path key={d} d={`M0,40 C${d * 16},28 ${-d * 16},14 0,2 C${d * 16},-10 ${-d * 16},-24 0,-36`} fill="none" stroke="#06b6d4" strokeWidth={4} />)}
          {[-1, 1].map((d) => <path key={"a" + d} d={`M0,-62 q${d * 18},${-16 + Math.sin(f / 4) * 6} ${d * 34},-4 q${-d * 14},4 ${-d * 34},10 Z`} fill="#fff" stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />)}
          <circle cx={0} cy={-72} r={6} fill={OURO} stroke={LINHA} strokeWidth={2} />
        </g>
      );
    case "compasso": // Arquimedes: compasso aberto
      return (
        <g transform={`translate(${m.d.x} ${m.d.y}) rotate(${Math.sin(f / 20) * 10})`}>
          <line x1={0} y1={0} x2={-22} y2={58} stroke="#94a3b8" strokeWidth={5} strokeLinecap="round" />
          <line x1={0} y1={0} x2={22} y2={58} stroke="#94a3b8" strokeWidth={5} strokeLinecap="round" />
          <line x1={-12} y1={32} x2={12} y2={32} stroke="#64748b" strokeWidth={3} />
          <circle r={7} fill={OURO} stroke={LINHA} strokeWidth={2.5} />
        </g>
      );
    case "lanterna": // Sócrates: lanterna de perguntas
      return (
        <g transform={`translate(${m.d.x} ${m.d.y})`}>
          <circle cx={0} cy={30} r={30 + Math.sin(f / 6) * 4} fill="#fde68a" opacity={0.35} />
          <line x1={0} y1={0} x2={0} y2={10} stroke={LINHA} strokeWidth={3} />
          <rect x={-14} y={10} width={28} height={36} rx={5} fill="#fde68a" stroke={LINHA} strokeWidth={3} />
          <rect x={-16} y={6} width={32} height={7} rx={3} fill="#8a5a10" stroke={LINHA} strokeWidth={2} />
          <text x={0} y={36} textAnchor="middle" fontSize={18} fontWeight={800} fill="#b45309">?</text>
        </g>
      );
    case "bussola": // Odisseu: bússola dourada
      return (
        <g transform={`translate(${m.d.x + 4} ${m.d.y})`}>
          <circle r={22} fill="#fff7df" stroke={OURO} strokeWidth={5} />
          <circle r={22} fill="none" stroke={LINHA} strokeWidth={2} />
          <g transform={`rotate(${Math.sin(f / 15) * 40})`}>
            <polygon points="0,-16 5,0 0,16 -5,0" fill="#38bdf8" stroke={LINHA} strokeWidth={1.5} />
            <polygon points="0,-16 5,0 -5,0" fill="#ef4444" />
          </g>
        </g>
      );
    case "trigo": // Deméter: feixe de trigo
      return (
        <g transform={`translate(${m.d.x} ${m.d.y}) rotate(${Math.sin(f / 18) * 5})`}>
          {[-8, 0, 8].map((x, k) => (
            <g key={x} transform={`rotate(${(k - 1) * 12})`}>
              <line x1={0} y1={40} x2={x * 0.5} y2={-40} stroke="#a16207" strokeWidth={3} />
              {[0, 1, 2, 3, 4].map((j) => <ellipse key={j} cx={x * 0.5 + (j % 2 ? 4 : -4)} cy={-40 + j * 8} rx={4} ry={7} fill="#eab308" stroke={LINHA} strokeWidth={1.5} />)}
            </g>
          ))}
          <rect x={-12} y={14} width={24} height={7} rx={3} fill="#16a34a" stroke={LINHA} strokeWidth={2} />
        </g>
      );
    default:
      return null;
  }
}

function olho(x: number, y: number, f: number, k: number, r = 5) {
  const pisca = (f + k * 37) % 120 < 5;
  return pisca
    ? <line key={k} x1={x - r} y1={y} x2={x + r} y2={y} stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
    : <g key={k}><ellipse cx={x} cy={y} rx={r} ry={r * 0.8} fill="#fff" stroke={LINHA} strokeWidth={2} /><circle cx={x + Math.sin(f / 30 + k) * r * 0.4} cy={y} r={r * 0.42} fill="#2a6fb0" /></g>;
}

export const Deus: React.FC<DeusProps> = ({ f, pose, atributo, toga, pele = "#f1c9a0", cabelo = "#3a2a20", barba = false, coroa = "nenhuma",
  olhos = "abertos", cemOlhos = false, inclina = 0, chama = 1, espelhar = false }) => {
  const m = maos(pose, f);
  const sentado = pose === "sentado";
  const resp = Math.sin(f / 16) * 1.5;
  const passo = pose === "andando" ? Math.sin(f / 4) : 0;
  const hop = pose === "festa" ? -Math.abs(Math.sin(f / 3)) * 8 : 0;
  const sombra = "rgba(0,0,0,0.22)";
  const braco = (o: Pt, h: Pt, k: number) => (
    <g key={k}>
      <line x1={o.x} y1={o.y} x2={h.x} y2={h.y} stroke={LINHA} strokeWidth={16} strokeLinecap="round" />
      <line x1={o.x} y1={o.y} x2={h.x} y2={h.y} stroke={pele} strokeWidth={10} strokeLinecap="round" />
      <circle cx={h.x} cy={h.y} r={8} fill={pele} stroke={LINHA} strokeWidth={3} />
    </g>
  );
  const cabeca = { x: 0, y: -186 + resp };
  return (
    <g transform={`translate(0 ${hop}) scale(${espelhar ? -1 : 1} 1)`}>
      <ellipse cx={0} cy={2 - hop} rx={58} ry={9} fill="#000" opacity={0.22} />
      {/* pernas e sandálias */}
      {sentado ? null : [-1, 1].map((d) => (
        <g key={d} transform={`translate(${d * 14 + passo * d * 10} 0)`}>
          <rect x={-6} y={-34} width={12} height={32} fill={pele} stroke={LINHA} strokeWidth={3} />
          <ellipse cx={d * 3} cy={-3} rx={12} ry={5} fill="#8a5a10" stroke={LINHA} strokeWidth={3} />
        </g>
      ))}
      {/* toga */}
      <path d={sentado ? "M-34,-150 L34,-150 L52,-50 L-52,-50 Z" : `M-34,-150 L34,-150 L${46 + passo * 4},-30 L${-46 + passo * 4},-30 Z`}
        fill={toga} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
      <path d={sentado ? "M6,-150 L34,-150 L52,-50 L18,-50 Z" : "M6,-150 L34,-150 L46,-30 L16,-30 Z"} fill={sombra} />
      <path d="M-34,-150 L30,-60" stroke="#fff" strokeOpacity={0.55} strokeWidth={9} strokeLinecap="round" />
      {[-24, -8, 8, 24].map((x) => <line key={x} x1={x * 0.8} y1={-120} x2={x * 1.3} y2={sentado ? -54 : -34} stroke={LINHA} strokeOpacity={0.18} strokeWidth={2} />)}
      <rect x={-36} y={-110} width={72} height={9} rx={4} fill={OURO} stroke={LINHA} strokeWidth={2.5} />
      {cemOlhos ? [[-20, -136], [18, -132], [-28, -92], [4, -86], [26, -74], [-12, -60], [-34, -48], [20, -46]].map(([x, y], k) => olho(x, y, f, k)) : null}
      {/* braço de trás, objeto, braço da frente */}
      {braco(OMBRO_E, m.e, 0)}
      {objeto(atributo, m, f, inclina, chama)}
      {braco(OMBRO_D, m.d, 1)}
      {/* pescoço e cabeça */}
      <rect x={-8} y={-166} width={16} height={18} fill={pele} stroke={LINHA} strokeWidth={3} />
      <g transform={`translate(${cabeca.x} ${cabeca.y})`}>
        <ellipse cx={0} cy={-8} rx={30} ry={24} fill={cabelo} stroke={LINHA} strokeWidth={3} />
        <circle cx={0} cy={0} r={25} fill={pele} stroke={LINHA} strokeWidth={3.5} />
        <path d="M-25,-6 Q-20,-30 0,-28 Q20,-30 25,-6 Q14,-18 0,-16 Q-14,-18 -25,-6 Z" fill={cabelo} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
        {barba ? <path d="M-22,4 Q-20,34 0,40 Q20,34 22,4 Q12,16 0,16 Q-12,16 -22,4 Z" fill={cabelo} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" /> : null}
        {olhos === "fechados"
          ? [-1, 1].map((d) => <path key={d} d={`M${d * 13 - 5},-2 q5,4 10,0`} fill="none" stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />)
          : [-1, 1].map((d) => (
            <g key={d}>
              <ellipse cx={d * 10} cy={-3} rx={olhos === "susto" ? 6 : 4.5} ry={olhos === "susto" ? 7 : 5.5} fill="#fff" stroke={LINHA} strokeWidth={2} />
              <circle cx={d * 10 + 1} cy={-2} r={2.4} fill={LINHA} />
            </g>
          ))}
        <path d={barba ? "M-6,12 Q0,16 6,12" : "M-7,11 Q0,17 7,11"} fill="none" stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
        {coroa === "louro" ? <g transform="translate(0 -6) scale(1 0.55)">
          {Array.from({ length: 12 }, (_, k) => {
            const a = Math.PI + (k / 11) * Math.PI;
            return <ellipse key={k} cx={Math.cos(a) * 28} cy={Math.sin(a) * 28} rx={9} ry={4} fill="#3f9b5a" stroke={LINHA} strokeWidth={1.5}
              transform={`rotate(${(a * 180) / Math.PI + 90} ${Math.cos(a) * 28} ${Math.sin(a) * 28})`} />;
          })}
        </g> : null}
        {coroa === "raios" ? Array.from({ length: 7 }, (_, k) => {
          const a = Math.PI * (1.15 + k * 0.117);
          return <polygon key={k} points={`${Math.cos(a - 0.08) * 26},${Math.sin(a - 0.08) * 26} ${Math.cos(a) * (44 + (k % 2) * 8)},${Math.sin(a) * (44 + (k % 2) * 8)} ${Math.cos(a + 0.08) * 26},${Math.sin(a + 0.08) * 26}`}
            fill={OURO} stroke={LINHA} strokeWidth={2} strokeLinejoin="round" />;
        }) : null}
        {coroa === "estrelas" ? [-18, 0, 18].map((x, k) => (
          <text key={x} x={x} y={-30 - (k === 1 ? 8 : 0)} textAnchor="middle" fontSize={16} fill={OURO} stroke={LINHA} strokeWidth={0.8}
            opacity={0.6 + 0.4 * Math.abs(Math.sin(f / 12 + k))}>★</text>
        )) : null}
      </g>
    </g>
  );
};
