import React from "react";
import { LINHA, OURO, PX } from "../Palco";
import type { Pt } from "../cinema";

// Sócrates investigador, como Atenas o descrevia: himation puído, descalço, careca, nariz chato, barba branca.
// Origem nos pés (0,0), ~240 de altura.
// Braço com cotovelo de verdade: a cena diz onde a mão está e o resto do corpo segue.

export type Objeto = "lente" | "taca" | "sinete" | "fio" | "nenhum";
export type Atuacao = {
  mao: Pt; maoE: Pt; objeto: Objeto; aponta?: boolean;
  /** -1 bravo, 0 neutro, 1 surpreso */ testa: number;
  /** 0 fechada .. 1 aberta */ boca: number;
  olhar: Pt; inclina: number;
  feliz?: boolean; dorme?: boolean;
};

const LINHO = "#f3ead6", LINHO_S = "#d3c3a0", PELE_S = "#c98f62", PELE = "#f1c9a0", BARBA = "#eef2f7", BARBA_S = "#c3ccd8", MANTO = "#b3243f", MANTO_S = "#7c142a", BRONZE = "#b8863b";

export function cotovelo(o: Pt, h: Pt, lado: number, L1 = 54, L2 = 52): { c: Pt; h: Pt } {
  const dx = h.x - o.x, dy = h.y - o.y, bruto = Math.hypot(dx, dy) || 1, d = Math.min(bruto, L1 + L2 - 1);
  const fim = { x: o.x + (dx / bruto) * d, y: o.y + (dy / bruto) * d };
  const a = Math.atan2(dy, dx) + lado * Math.acos(Math.min(1, Math.max(-1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))));
  return { c: { x: o.x + Math.cos(a) * L1, y: o.y + Math.sin(a) * L1 }, h: fim };
}

/** `cor` = manga do manto; sem cor, o braço fica nu (o himation deixa o ombro direito de fora). */
const Braco: React.FC<{ o: Pt; h: Pt; lado: number; cor?: string; aponta?: boolean }> = ({ o, h, lado, cor, aponta = false }) => {
  const b = cotovelo(o, h, lado), d = `M${o.x},${o.y} L${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`;
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      <path d={d} stroke={LINHA} strokeWidth={21} /><path d={d} stroke={PELE} strokeWidth={14.5} />
      <path d={`M${o.x},${o.y + 5} L${b.c.x},${b.c.y + 4}`} stroke={PELE_S} strokeWidth={4} opacity={0.6} />
      {aponta ? <g><path d={`M${b.h.x},${b.h.y} l24,-3`} stroke={LINHA} strokeWidth={13} /><path d={`M${b.h.x},${b.h.y} l24,-3`} stroke={PELE} strokeWidth={7.5} /></g> : null}
      <circle cx={b.h.x} cy={b.h.y} r={11.5} fill={PELE} stroke={LINHA} strokeWidth={3} />
      {cor ? <g><path d={`M${o.x},${o.y} L${b.c.x},${b.c.y}`} stroke={LINHA} strokeWidth={33} /><path d={`M${o.x},${o.y} L${b.c.x},${b.c.y}`} stroke={cor} strokeWidth={26} />
        <path d={`M${b.c.x - 11},${b.c.y - 4} q4,30 12,40 q10,-14 10,-38 Z`} fill={cor} stroke={LINHA} strokeWidth={3} /></g> : null}
    </g>
  );
};

const NaMao: React.FC<{ o: Objeto }> = ({ o }) => {
  if (o === "taca") return (                              // kylix: a taça de duas alças
    <g stroke={LINHA} strokeWidth={3} strokeLinejoin="round">
      <path d="M-22,-13 q-17,-4 -12,7 q4,6 16,3 M22,-13 q17,-4 12,7 q-4,6 -16,3" fill="none" stroke={LINHA} strokeWidth={5} />
      <path d="M-25,-16 H25 Q20,4 5,6 L5,14 L14,18 H-14 L-5,14 L-5,6 Q-20,4 -25,-16 Z" fill="#c2541f" />
      <path d="M-21,-9 H21" stroke={LINHA} strokeWidth={4} strokeDasharray="5 3" /><ellipse cy={-16} rx={25} ry={4.5} fill="#4c0519" />
    </g>);
  if (o === "sinete") return (
    <g stroke={LINHA} strokeWidth={3} strokeLinejoin="round">
      <rect x={-15} y={10} width={30} height={10} rx={3} fill={MANTO} /><path d="M-11,10 L-5,-8 H5 L11,10 Z" fill={BRONZE} /><circle cy={-13} r={8} fill="none" stroke={LINHA} strokeWidth={8} /><circle cy={-13} r={8} fill="none" stroke={OURO} strokeWidth={4} />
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
  const lente = a.objeto === "lente";
  const cab: Pt = { x: 4 + a.inclina * 0.5, y: -190 + resp };
  const ox = a.olhar.x * 3.2, oy = a.olhar.y * 2.4;
  return (
    <g>
      <g transform={`rotate(${a.inclina} 0 -20)`}>
        {/* pés descalços, túnica de linho e o himation carmesim preso no ombro */}
        {[-20, 22].map((x) => <path key={x} d={`M${x - 8},-26 V-4 q0,6 9,6 h14 q4,-7 -9,-10 V-26 Z`} fill={PELE} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />)}
        <path d={`M-40,-150 Q0,-160 42,-150 L${50 + vento},-16 L${-48 + vento * 0.6},-16 Z`} fill={LINHO} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d={`M30,-140 L${34 + vento},-20 M18,-120 L${20 + vento},-20`} stroke={LINHO_S} strokeWidth={4} fill="none" />
        <path d="M12,-152 Q22,-130 42,-128 L42,-150 Z" fill={PELE} stroke={LINHA} strokeWidth={3} />
        <path d={`M-44,-148 Q-28,-162 -8,-155 C6,-124 34,-104 50,-84 L${57 + vento},-40 Q${24 + vento},-18 ${-56 + vento * 0.6},-8 Q-56,-90 -44,-148 Z`} fill={MANTO} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d={`M-26,-152 C-14,-112 22,-84 ${53 + vento},-66 M-38,-140 C-30,-92 8,-56 ${54 + vento},-50 M-46,-112 C-42,-70 -18,-42 ${22 + vento},-28 M-50,-74 Q-44,-42 ${-26 + vento},-18`} fill="none" stroke={MANTO_S} strokeWidth={4} strokeLinecap="round" />
        <path d={`M${-55 + vento * 0.6},-16 Q${24 + vento},-27 ${57 + vento},-49`} fill="none" stroke={OURO} strokeWidth={4} strokeDasharray="7 4" />
        {/* remendo: ele usava o mesmo manto o ano todo */}
        <g transform="rotate(-12 -22 -58)"><rect x={-32} y={-68} width={20} height={18} fill="#c9566b" stroke={LINHA} strokeWidth={2} strokeDasharray="4 3" /></g>

        <Braco o={{ x: -34, y: -138 }} h={a.maoE} lado={1} cor={MANTO} />

        {/* cabeça */}
        <g transform={`translate(${cab.x} ${cab.y}) rotate(${a.olhar.x * 3 - a.inclina * 0.5})`}>
          {/* careca com cabelo branco só dos lados */}
          {[-1, 1].map((d) => <path key={d} d={`M${d * 20},-18 q${d * 17},0 ${d * 15},15 q${d * 5},10 ${-d * 4},17 q${-d * 8},2 ${-d * 10},-6 Z`} fill={BARBA_S} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />)}
          <path d="M-27,2 C-30,-44 30,-44 27,2 Q22,27 0,27 Q-22,27 -27,2 Z" fill={PELE} stroke={LINHA} strokeWidth={3.5} />
          <path d="M-13,-25 Q-8,-31 0,-31" stroke="#fff" strokeWidth={4} fill="none" strokeLinecap="round" opacity={0.75} />
          {[-21, -16].map((y, k) => <path key={y} d={`M${-10 + k * 2},${y - a.testa * 1.5} q10,-3 ${20 - k * 4},0`} stroke={PELE_S} strokeWidth={2} fill="none" strokeLinecap="round" />)}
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
          <path d="M-2,-3 q-8,8 -2,11 h9 q7,-3 -1,-11" fill={PELE} stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
        </g>

        {/* braço da frente, com o que ele segura */}
        <Braco o={{ x: 36, y: -138 }} h={a.mao} lado={1} aponta={a.aponta} />
        {lente ? (
          <g transform={`translate(${a.mao.x} ${a.mao.y})`}>
            <line x1={0} y1={6} x2={-9} y2={-22} stroke={LINHA} strokeWidth={11} strokeLinecap="round" />
            <line x1={0} y1={6} x2={-9} y2={-22} stroke="#8f5520" strokeWidth={6} strokeLinecap="round" />
            {/* a lente de cristal na frente do olho: olho gigante */}
            <g transform="translate(-17 -46)">
              <circle r={27} fill="#e0f2fe" stroke={LINHA} strokeWidth={9} />
              <circle r={27} fill={PELE} stroke={OURO} strokeWidth={5} />
              <ellipse cy={1} rx={20} ry={pisca ? 2 : 17} fill="#fff" stroke={LINHA} strokeWidth={2.5} />
              {pisca ? null : <g><circle cx={ox * 2.2} cy={1 + oy * 2} r={10} fill="#2563eb" stroke={LINHA} strokeWidth={2} /><circle cx={ox * 2.2} cy={1 + oy * 2} r={4.6} fill={LINHA} /><circle cx={ox * 2.2 - 3} cy={-3 + oy * 2} r={2.6} fill="#fff" /></g>}
              <path d="M-18,-12 A22 22 0 0 1 -4,-22" stroke="#fff" strokeWidth={5} fill="none" strokeLinecap="round" opacity={0.85} />
            </g>
          </g>
        ) : <g transform={`translate(${a.mao.x} ${a.mao.y})`}><NaMao o={a.objeto} /></g>}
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
