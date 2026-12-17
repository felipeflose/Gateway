import React from "react";
import { LINHA, OURO, PX } from "../Palco";
import type { Pt } from "../cinema";

// Sócrates detetive: sobretudo por cima da toga carmesim, chapéu, barba branca. Origem nos pés (0,0), ~250 de altura.
// Braço com cotovelo de verdade: a cena diz onde a mão está e o resto do corpo segue.

export type Objeto = "lupa" | "caneca" | "carimbo" | "fio" | "nenhum";
export type Atuacao = {
  mao: Pt; maoE: Pt; objeto: Objeto; aponta?: boolean;
  /** -1 bravo, 0 neutro, 1 surpreso */ testa: number;
  /** 0 fechada .. 1 aberta */ boca: number;
  olhar: Pt; inclina: number;
  /** quanto o chapéu sobe na mão (cumprimento) */ chapeu: number;
  feliz?: boolean; dorme?: boolean;
};

const CASACO = "#b48a58", CASACO_S = "#8a6438", PELE = "#f1c9a0", BARBA = "#eef2f7", BARBA_S = "#c3ccd8", FELTRO = "#4a3428", TOGA = "#e11d48";

export function cotovelo(o: Pt, h: Pt, lado: number, L1 = 54, L2 = 52): { c: Pt; h: Pt } {
  const dx = h.x - o.x, dy = h.y - o.y, bruto = Math.hypot(dx, dy) || 1, d = Math.min(bruto, L1 + L2 - 1);
  const fim = { x: o.x + (dx / bruto) * d, y: o.y + (dy / bruto) * d };
  const a = Math.atan2(dy, dx) + lado * Math.acos(Math.min(1, Math.max(-1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))));
  return { c: { x: o.x + Math.cos(a) * L1, y: o.y + Math.sin(a) * L1 }, h: fim };
}

const Braco: React.FC<{ o: Pt; h: Pt; lado: number; cor: string; aponta?: boolean }> = ({ o, h, lado, cor, aponta = false }) => {
  const b = cotovelo(o, h, lado);
  const d = `M${o.x},${o.y} L${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`;
  const p = { x: b.c.x + (b.h.x - b.c.x) * 0.66, y: b.c.y + (b.h.y - b.c.y) * 0.66 };
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      <path d={d} stroke={LINHA} strokeWidth={27} />
      <path d={`M${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`} stroke={LINHA} strokeWidth={17} />
      <path d={`M${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`} stroke={PELE} strokeWidth={11} />
      {aponta ? <g><path d={`M${b.h.x},${b.h.y} l24,-3`} stroke={LINHA} strokeWidth={13} /><path d={`M${b.h.x},${b.h.y} l24,-3`} stroke={PELE} strokeWidth={7.5} /></g> : null}
      <circle cx={b.h.x} cy={b.h.y} r={11.5} fill={PELE} stroke={LINHA} strokeWidth={3} />
      <path d={`M${o.x},${o.y} L${b.c.x},${b.c.y} L${p.x},${p.y}`} stroke={LINHA} strokeWidth={27} />
      <path d={`M${o.x},${o.y} L${b.c.x},${b.c.y} L${p.x},${p.y}`} stroke={cor} strokeWidth={21} />
    </g>
  );
};

const NaMao: React.FC<{ o: Objeto; f: number }> = ({ o, f }) => {
  if (o === "caneca") return (
    <g>
      <path d="M12,-12 q14,2 12,14 q-2,10 -13,8" fill="none" stroke={LINHA} strokeWidth={5} />
      <rect x={-14} y={-18} width={27} height={30} rx={4} fill="#f8fafc" stroke={LINHA} strokeWidth={3} />
      <text x={-1} y={3} textAnchor="middle" fontFamily={PX} fontSize={11} fill={TOGA}>?</text>
      {[0, 1].map((k) => { const t = ((f + k * 24) % 48) / 48; return <path key={k} d={`M${-6 + k * 9},${-22 - t * 22} q5,-5 0,-10 q-5,-5 0,-10`} stroke="#fff" strokeWidth={2.5} fill="none" opacity={(1 - t) * 0.6} />; })}
    </g>);
  if (o === "carimbo") return (
    <g>
      <rect x={-17} y={10} width={34} height={11} rx={2} fill="#7f1d1d" stroke={LINHA} strokeWidth={3} />
      <path d="M-7,10 L-5,-8 L5,-8 L7,10 Z" fill="#92400e" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
      <circle cy={-12} r={9} fill="#b45309" stroke={LINHA} strokeWidth={3} />
    </g>);
  return null;
};

/** a mão não vai além do comprimento do braço */
const alcance = (a: Atuacao): Atuacao => ({ ...a, mao: cotovelo({ x: 36, y: -138 }, a.mao, 1).h });

export const Detetive: React.FC<{ f: number; a: Atuacao }> = ({ f, a: pedido }) => {
  const a = alcance(pedido);
  const resp = Math.sin(f / 17) * 1.6;
  const pisca = !a.dorme && !a.feliz && f % 130 < 5;
  const vento = Math.sin(f / 14) * 3;
  const lupa = a.objeto === "lupa";
  const cab: Pt = { x: 4 + a.inclina * 0.5, y: -190 + resp };
  const ox = a.olhar.x * 3.2, oy = a.olhar.y * 2.4;
  return (
    <g>
      <g transform={`rotate(${a.inclina} 0 -20)`}>
        {/* sobretudo */}
        <path d={`M-40,-150 L42,-150 L${62 + vento},4 L${-58 + vento * 0.6},4 Z`} fill={CASACO} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d={`M14,-150 L42,-150 L${62 + vento},4 L${26 + vento},4 Z`} fill={CASACO_S} opacity={0.65} />
        <polygon points="-16,-152 20,-152 4,-82" fill={TOGA} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
        <path d="M-9,-146 L3,-96 M11,-146 L4,-100" stroke="#881337" strokeWidth={2} />
        <path d="M4,-82 L6,2" stroke={LINHA} strokeWidth={2.5} />
        {/* gola levantada e lapelas */}
        <polygon points="-40,-150 -14,-156 4,-82 -24,-112" fill={CASACO} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
        <polygon points="42,-150 18,-156 4,-82 30,-112" fill={CASACO_S} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
        <rect x={-49} y={-76} width={102} height={13} rx={4} fill="#5b3b1c" stroke={LINHA} strokeWidth={3} />
        <rect x={-6} y={-79} width={21} height={19} rx={3} fill={OURO} stroke={LINHA} strokeWidth={3} />
        {[-104, -44].map((y) => <circle key={y} cx={20} cy={y} r={4} fill="#3b2412" stroke={LINHA} strokeWidth={1.5} />)}

        <Braco o={{ x: -34, y: -138 }} h={a.maoE} lado={1} cor={CASACO_S} />

        {/* cabeça */}
        <g transform={`translate(${cab.x} ${cab.y}) rotate(${a.olhar.x * 3 - a.inclina * 0.5})`}>
          <ellipse cx={0} cy={2} rx={33} ry={28} fill={BARBA_S} stroke={LINHA} strokeWidth={3} />
          <circle r={27} fill={PELE} stroke={LINHA} strokeWidth={3.5} />
          {/* barba de filósofo, que balança quando ele fala */}
          <path d={`M-28,-1 C-32,30 -22,${50 + a.boca * 5} ${2 + vento * 0.7},${58 + a.boca * 7} C24,${50 + a.boca * 5} 33,28 28,-1 C20,12 10,9 0,9 C-10,9 -20,12 -28,-1 Z`} fill={BARBA} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          {[-13, 0, 13].map((x) => <path key={x} d={`M${x},26 q${x * 0.2 + vento * 0.3},10 ${x * 0.1},20`} stroke={BARBA_S} strokeWidth={3} fill="none" strokeLinecap="round" />)}
          <path d={`M-15,13 Q-7,5 0,10 Q8,5 16,13 Q8,${17} 0,14 Q-8,17 -15,13 Z`} fill={BARBA} stroke={LINHA} strokeWidth={2} />
          {a.boca > 0.08 ? <ellipse cx={1} cy={18} rx={6.5} ry={1.5 + a.boca * 6} fill="#5a0f1e" stroke={LINHA} strokeWidth={2} />
            : a.feliz ? <path d="M-7,17 Q1,24 9,17" fill="none" stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" /> : null}
          {/* olhos, sobrancelhas, nariz */}
          {[-1, 1].map((d) => (
            <g key={d}>
              {a.dorme || pisca ? <line x1={d * 11 - 6} y1={-4} x2={d * 11 + 6} y2={-4} stroke={LINHA} strokeWidth={3} strokeLinecap="round" />
                : a.feliz ? <path d={`M${d * 11 - 6},-3 q6,-8 12,0`} fill="none" stroke={LINHA} strokeWidth={3} strokeLinecap="round" />
                : <g><ellipse cx={d * 11} cy={-4} rx={6.4} ry={5.6 + Math.max(0, a.testa) * 2.4} fill="#fff" stroke={LINHA} strokeWidth={2} />
                    <circle cx={d * 11 + ox} cy={-4 + oy} r={3} fill={LINHA} /></g>}
              <line x1={d * 4} y1={-13 - a.testa * 5 - Math.min(0, a.testa) * -3} x2={d * 20} y2={-14 - Math.max(0, a.testa) * 5 + Math.min(0, a.testa) * 5} stroke={BARBA} strokeWidth={6} strokeLinecap="round" />
            </g>
          ))}
          <path d="M1,-4 q8,8 1,11 q-6,1 -6,-4" fill={PELE} stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
          {/* chapéu */}
          <g transform={`translate(${a.chapeu * 26} ${-a.chapeu * 34}) rotate(${a.chapeu * 18 - 3})`}>
            <path d="M-24,-19 C-27,-50 -12,-53 0,-46 C12,-53 28,-48 25,-19 Z" fill={FELTRO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
            <path d="M-25,-27 Q0,-20 26,-27 L25,-18 Q0,-12 -24,-18 Z" fill={TOGA} stroke={LINHA} strokeWidth={2.5} />
            <path d="M-46,-15 Q0,-32 46,-15 Q36,-6 0,-11 Q-36,-6 -46,-15 Z" fill={FELTRO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
            <path d="M-14,-44 Q-18,-36 -17,-30" stroke="#7a5a46" strokeWidth={3} fill="none" strokeLinecap="round" />
          </g>
        </g>

        {/* braço da frente, com o que ele segura */}
        <Braco o={{ x: 36, y: -138 }} h={a.mao} lado={1} cor={CASACO} aponta={a.aponta} />
        {lupa ? (
          <g transform={`translate(${a.mao.x} ${a.mao.y})`}>
            <line x1={0} y1={6} x2={-9} y2={-22} stroke={LINHA} strokeWidth={11} strokeLinecap="round" />
            <line x1={0} y1={6} x2={-9} y2={-22} stroke="#92400e" strokeWidth={6} strokeLinecap="round" />
            {/* a lupa na frente do olho: olho gigante */}
            <g transform="translate(-17 -46)">
              <circle r={27} fill="#e0f2fe" stroke={LINHA} strokeWidth={9} />
              <circle r={27} fill={PELE} stroke={OURO} strokeWidth={5} />
              <ellipse cy={1} rx={20} ry={pisca ? 2 : 17} fill="#fff" stroke={LINHA} strokeWidth={2.5} />
              {pisca ? null : <g><circle cx={ox * 2.2} cy={1 + oy * 2} r={10} fill="#2563eb" stroke={LINHA} strokeWidth={2} /><circle cx={ox * 2.2} cy={1 + oy * 2} r={4.6} fill={LINHA} /><circle cx={ox * 2.2 - 3} cy={-3 + oy * 2} r={2.6} fill="#fff" /></g>}
              <path d="M-18,-12 A22 22 0 0 1 -4,-22" stroke="#fff" strokeWidth={5} fill="none" strokeLinecap="round" opacity={0.85} />
            </g>
          </g>
        ) : <g transform={`translate(${a.mao.x} ${a.mao.y})`}><NaMao o={a.objeto} f={f} /></g>}
      </g>
      {a.dorme ? [0, 1, 2].map((k) => { const z = (f + k * 30) % 90; return <text key={k} x={40 + z * 0.4} y={-230 - z * 0.5} fontFamily={PX} fontSize={12 + k * 3} fill="#e2e8f0" opacity={Math.sin((z / 90) * Math.PI)}>Z</text>; }) : null}
    </g>
  );
};

/** O moscardo de Atenas: a mosca que não deixa ninguém em paz. */
export const Moscardo: React.FC<{ p: Pt; f: number; s?: number; rastro: Pt[] }> = ({ p, f, s = 1, rastro }) => (
  <g>
    {rastro.map((r, k) => <circle key={k} cx={r.x} cy={r.y} r={1.6 * s} fill="#fde68a" opacity={0.5 * (1 - k / rastro.length)} />)}
    <g transform={`translate(${p.x} ${p.y}) scale(${s})`}>
      {[-1, 1].map((d) => <ellipse key={d} cx={d * 7} cy={-7} rx={9} ry={f % 2 ? 2.5 : 6} fill="#e0f2fe" stroke={LINHA} strokeWidth={1.2} opacity={0.85} transform={`rotate(${d * 28} 0 -4)`} />)}
      <ellipse rx={6} ry={8} fill="#facc15" stroke={LINHA} strokeWidth={2} />
      <path d="M-5.5,-1 h11 M-5,4 h10" stroke={LINHA} strokeWidth={2.2} />
      <circle cy={-9} r={5} fill={LINHA} />
      <circle cx={-2} cy={-10} r={1.6} fill="#f43f5e" /><circle cx={2} cy={-10} r={1.6} fill="#f43f5e" />
    </g>
  </g>
);
