import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { LINHA } from "../mito/Palco";
import { Rosto } from "../mito/oficios/rostos";

export type Dados = { epicos: number; cards: number; a_fazer: number; dev: number; feitos: number; qa: number; prod: number; recusadas: number };
export const W = 960, H = 500;
const Placa: React.FC<{ x: number; y: number; nome: string; v: number; cor: string; entra: number; sufixo?: string }> = ({ x, y, nome, v, cor, entra, sufixo }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig();
  const s = spring({ frame: f - entra, fps, config: { damping: 14 } });
  const n = Math.round(interpolate(f, [entra, entra + 45], [0, v], { ...preso, easing: Easing.out(Easing.cubic) }));
  return (
    <g transform={`translate(${x},${y + (1 - s) * 12})`} opacity={Math.min(1, s)}>
      <rect x={-6} y={-30} width={150} height={48} rx={10} fill="#0b1224" opacity={0.85} stroke={cor} strokeWidth={1.5} />
      <text x={6} y={-13} fill="#cbd5e1" fontSize={10.5} letterSpacing={0.5}>{nome.toUpperCase()}</text>
      <text x={6} y={10} fill="#f8fafc" fontSize={21} fontWeight={700}>{n.toLocaleString("pt-BR")}{sufixo ? <tspan fontSize={11} fontWeight={400} fill="#94a3b8"> {sufixo}</tspan> : null}</text>
    </g>
  );
};

const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
type P = [number, number];
const L = { stroke: LINHA, strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;

// as paradas da viagem, na ordem da Odisseia
const PORTOS: { nome: string; x: number; y: number }[] = [
  { nome: "Troia", x: 80, y: 300 },
  { nome: "Lotófagos", x: 240, y: 180 },
  { nome: "Eana", x: 400, y: 320 },
  { nome: "Cila e Caríbdis", x: 560, y: 180 },
  { nome: "Ogígia", x: 720, y: 320 },
  { nome: "Ítaca", x: 880, y: 205 },
];

// ponto da rota entre dois portos (curva suave)
const trecho = (i: number, t: number): P => {
  const a = PORTOS[i], b = PORTOS[i + 1], s = t * t * (3 - 2 * t);
  return [a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * s + 52];
};
const linha = (i: number) => "M" + Array.from({ length: 25 }, (_, k) => trecho(i, k / 24).join(",")).join(" L");

const Ilha: React.FC<{ x: number; y: number; children: React.ReactNode }> = ({ x, y, children }) => (
  <g transform={`translate(${x},${y})`}>
    <path d="M-72,14 C-66,-14 -30,-22 0,-20 C40,-24 70,-8 74,14 C40,30 -40,30 -72,14 Z" fill="#c9a86a" {...L} />
    <path d="M-52,6 C-36,-16 30,-20 54,4 C20,14 -20,14 -52,6 Z" fill="#4d7c46" />
    {children}
  </g>
);

const cenas = (f: number): React.ReactNode[] => [
  // Troia: muralha e o cavalo
  <g key="troia">
    <path d="M-50,-4 V-40 h12 v8 h10 v-8 h12 v8 h10 v-8 h12 V-4 Z" fill="#d6c3a0" {...L} />
    <path d="M16,-2 V-20 h26 l6,-22 l14,6 l-6,6 l-4,30 h-8 v-14 h-14 v14 Z" fill="#8a5a2b" {...L} />
  </g>,
  // Lotófagos: quem come a flor esquece de seguir viagem (o que está a fazer)
  <g key="lotofagos">
    {[-34, 0, 34].map((x, k) => (
      <g key={x} transform={`translate(${x},${-22 - (k % 2) * 10}) scale(${1 + Math.sin(f / 14 + k) * 0.06})`}>
        <path d={`M0,4 V${22 + (k % 2) * 10}`} stroke="#166534" strokeWidth={5} />
        {[-60, -20, 20, 60].map((g) => <path key={g} d="M0,4 C-10,-6 -7,-20 0,-24 C7,-20 10,-6 0,4 Z" fill="#f9a8d4" {...L} strokeWidth={2} transform={`rotate(${g})`} />)}
        <circle r={5} fill="#fde047" {...L} strokeWidth={2} />
      </g>
    ))}
  </g>,
  // Eana: o palácio de Circe
  <g key="eana">
    <path d="M-40,-36 L0,-60 L40,-36 Z" fill="#c4b5fd" {...L} />
    {[-30, -10, 10, 30].map((x) => <rect key={x} x={x - 4} y={-36} width={8} height={32} fill="#ede9fe" {...L} />)}
    {[0, 1, 2].map((k) => <circle key={k} cx={46 + Math.sin(f / 11 + k * 2) * 6} cy={-20 - ((f * 0.5 + k * 18) % 54)} r={4} fill="#c084fc" opacity={0.7} />)}
  </g>,
  // Cila e Caríbdis: o rochedo e o redemoinho
  <g key="cila">
    <path d="M-50,-2 L-34,-52 L-22,-34 L-10,-64 L8,-2 Z" fill="#64748b" {...L} />
    <g transform="translate(40,-10)">
      {[26, 18, 10].map((r, k) => <ellipse key={r} rx={r} ry={r * 0.45} fill="none" stroke="#e0f2fe" strokeWidth={2.5} strokeDasharray={`${r * 2.6} ${r}`} strokeDashoffset={-f * (1.5 + k)} />)}
    </g>
  </g>,
  // Ogígia: a ilha de Calipso, que segura o Odisseu antes de ele chegar em casa (o QA)
  <g key="ogigia">
    <path d="M-6,-6 C-2,-28 2,-44 10,-56" fill="none" stroke="#7c4a21" strokeWidth={8} strokeLinecap="round" />
    {[-70, -25, 20, 65, 110].map((g) => <path key={g} d="M0,0 C14,-12 32,-10 42,4 C28,0 14,2 0,0 Z" fill="#22a05a" {...L} transform={`translate(10,-56) rotate(${g - 30 + Math.sin(f / 20 + g) * 4})`} />)}
  </g>,
  // Ítaca: a casa e a oliveira
  <g key="itaca">
    <path d="M-44,-4 V-32 L-22,-50 L0,-32 V-4 Z" fill="#fef3c7" {...L} />
    <path d="M-48,-30 L-22,-54 L4,-30" fill="none" stroke="#c2410c" strokeWidth={7} strokeLinecap="round" />
    <rect x={-28} y={-22} width={12} height={18} fill="#7c4a21" {...L} />
    <path d="M30,-4 V-24" stroke="#7c4a21" strokeWidth={7} />
    <circle cx={30} cy={-38} r={19} fill="#84a95b" {...L} />
  </g>,
];

const HOMENS = 12, CILA = 3;

const Soldado: React.FC<{ x: number; y: number; giro?: number; esc?: number }> = ({ x, y, giro = 0, esc = 1 }) => (
  <g transform={`translate(${x},${y}) rotate(${giro}) scale(${esc})`}>
    <circle r={6.5} fill="#e8b48a" {...L} strokeWidth={2} />
    <path d="M-7,-1 C-7,-11 7,-11 7,-1 Z" fill="#b45309" {...L} strokeWidth={2} />
    <path d="M-5,-9 C-2,-17 7,-16 8,-8" fill="none" stroke="#ef4444" strokeWidth={3.5} strokeLinecap="round" />
  </g>
);
// lugar de cada homem no convés: duas fileiras, sem tapar o Odisseu
const banco = (k: number): P => [(k % 2 ? 6 : -40) + Math.floor(k / 4) * 11 + (k % 2 ? 0 : (k % 4) * 3), k % 2 ? -16 : -13];

const Barco: React.FC<{ perdidos: number }> = ({ perdidos }) => {
  const f = useCurrentFrame(), n = PORTOS.length - 1;
  // 3 s por trecho, parando um instante em cada porto; ao chegar em Ítaca, recomeça
  const volta = f % (n * 90 + 60), i = Math.min(n - 1, Math.floor(volta / 90));
  const t = interpolate(volta - i * 90, [15, 90], [0, 1], { ...preso, easing: Easing.inOut(Easing.sin) });
  const [x, y] = trecho(i, t);
  // em Cila e Caríbdis os últimos homens são arrancados do convés, um de cada vez
  const agora = volta - CILA * 90, ficam = HOMENS - perdidos;
  const sumiu = (k: number) => k >= ficam && agora >= (k - ficam) * 4;
  const [cx, cy] = trecho(CILA, 0), [rx, ry] = [PORTOS[CILA].x + 40, PORTOS[CILA].y - 10];
  const bote = interpolate(agora, [-8, 4, 30, 45], [0, 1, 1, 0], preso);
  return (
    <g>
      {[-26, -6, 14].map((dx, k) => {
        const hx = PORTOS[CILA].x + dx + (cx - PORTOS[CILA].x - dx) * bote * 0.8;
        const hy = PORTOS[CILA].y - 30 - k * 8 + (cy - PORTOS[CILA].y + 10) * bote * 0.8;
        return bote > 0 ? (
          <g key={k}>
            <path d={`M${PORTOS[CILA].x - 22},${PORTOS[CILA].y - 34} Q${hx - 30},${hy - 40} ${hx},${hy}`} fill="none" stroke="#365314" strokeWidth={9} strokeLinecap="round" />
            <circle cx={hx} cy={hy} r={9} fill="#4d7c0f" {...L} />
            <circle cx={hx + 3} cy={hy - 2} r={2.2} fill="#fde047" />
          </g>
        ) : null;
      })}
      {Array.from({ length: perdidos }, (_, n) => {
        const q = interpolate(agora - n * 4, [0, 34], [0, 1], preso);
        if (q <= 0 || q >= 1) return null;
        const [bx, by] = banco(ficam + n);
        return <Soldado key={n} x={cx + bx + (rx - cx - bx) * q} y={cy + by + (ry - cy - by) * q - Math.sin(Math.PI * q) * 60} giro={q * 900} esc={1 - q * 0.6} />;
      })}
    <g transform={`translate(${x},${y + Math.sin(f / 9) * 3}) rotate(${Math.sin(f / 13) * 3})`}>
      <path d="M0,-6 V-74" stroke="#7c4a21" strokeWidth={5} strokeLinecap="round" />
      <path d={`M3,-72 C${34 + Math.sin(f / 7) * 5},-62 ${34 + Math.sin(f / 7) * 5},-40 3,-28 Z`} fill="#fef3c7" {...L} />
      <g transform="translate(-16,-30) scale(0.34)"><Rosto id="odisseu" f={f} clip="rio-od" /></g>
      <path d="M-44,-12 C-34,14 34,14 46,-14 L52,-26 L36,-12 L-36,-10 L-50,-24 Z" fill="#9a5b2e" {...L} />
      {Array.from({ length: HOMENS }, (_, k) => (sumiu(k) ? null : <Soldado key={k} x={banco(k)[0]} y={banco(k)[1] + Math.sin(f / 6 + k)} />))}
      <circle cx={28} cy={-4} r={4} fill="#fef3c7" {...L} />
    </g>
    </g>
  );
};

export const Rio: React.FC<{ d: Dados }> = ({ d }) => {
  const f = useCurrentFrame();
  const larg = (v: number) => Math.max(6, (46 * v) / (d.cards || 1));
  // a corrente que liga os portos tem a largura do que passa por ela
  const passam = d.qa ? (d.feitos * d.prod) / d.qa : 0;
  const correntes = [d.cards, d.dev + d.feitos, d.feitos, passam, passam].map(larg);
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#10325a 0%, #0b2a4a 45%, #071c33 100%)", borderRadius: 14, fontFamily: "system-ui, sans-serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="100%">
        {Array.from({ length: 46 }, (_, k) => {
          const x = (k * 167 + f * 0.4) % (W + 60) - 30, y = 30 + ((k * 89) % (H - 60));
          return <path key={k} d={`M${x},${y} q8,-6 16,0 q8,6 16,0`} fill="none" stroke="#7dd3fc" strokeWidth={1.6} opacity={0.2} />;
        })}
        {correntes.map((w, i) => (
          <g key={i}>
            <path d={linha(i)} fill="none" stroke="#38bdf8" strokeWidth={w} strokeLinecap="round" opacity={0.55} />
            <path d={linha(i)} fill="none" stroke="#e0f2fe" strokeWidth={2} strokeDasharray="10 16" strokeDashoffset={-f * 1.4} />
          </g>
        ))}
        {PORTOS.map((p, i) => <Ilha key={p.nome} x={p.x} y={p.y}>{cenas(f)[i]}</Ilha>)}
        <Barco perdidos={d.qa ? Math.round((HOMENS * d.recusadas) / d.qa) : 0} />
        <Placa x={16} y={60} nome="Troia · Épicos" v={d.epicos} cor="#fbbf24" entra={4} />
        <Placa x={16} y={440} nome="Troia · Cards" v={d.cards} cor="#fbbf24" entra={10} />
        <Placa x={170} y={60} nome="Lotófagos · A fazer" v={d.a_fazer} cor="#f9a8d4" entra={20} />
        <Placa x={330} y={440} nome="Eana · Em dev" v={d.dev} cor="#c084fc" entra={34} />
        <Placa x={490} y={60} nome="Soldados perdidos" v={d.recusadas} cor="#f87171" entra={48} />
        <Placa x={650} y={440} nome="Ogígia · QA" v={d.qa} sufixo="entregas" cor="#4ade80" entra={60} />
        <Placa x={802} y={60} nome="Ítaca · Prod" v={d.prod} sufixo="entregas" cor="#34d399" entra={72} />
      </svg>
    </AbsoluteFill>
  );
};
