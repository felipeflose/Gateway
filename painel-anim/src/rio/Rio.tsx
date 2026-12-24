import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export type Dados = { epicos: number; cards: number; a_fazer: number; dev: number; feitos: number; qa: number; prod: number; recusadas: number };
export const W = 960, H = 420;
const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const meio = (x: number) => 210 + 52 * Math.sin(x / 118) + 14 * Math.sin(x / 47);
const suave = (t: number) => { const k = Math.min(1, Math.max(0, t)); return k * k * (3 - 2 * k); };

// um rio só: a largura em cada ponto é a quantidade que chega até ali
const largura = (d: Dados, x: number) => {
  const w = (v: number) => Math.max(5, (130 * v) / (d.cards || 1));
  const trechos: [number, number][] = [
    [0, w(d.cards)], // nascente: todos os cards, a fazer incluído
    [240, w(d.dev + d.feitos)], // deságua em dev
    [470, w(d.feitos)], // segue para o QA
    [700, w(d.qa ? (d.feitos * d.prod) / d.qa : 0)], // o que chega na prod
  ];
  return trechos.reduce((atual, [x0, alvo], i) => (i ? atual + (alvo - atual) * suave((x - x0) / 150) : alvo), 0);
};

const Placa: React.FC<{ x: number; y: number; nome: string; v: number; cor: string; entra: number; sufixo?: string }> = ({ x, y, nome, v, cor, entra, sufixo }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig();
  const s = spring({ frame: f - entra, fps, config: { damping: 14 } });
  const n = Math.round(interpolate(f, [entra, entra + 45], [0, v], { ...preso, easing: Easing.out(Easing.cubic) }));
  return (
    <g transform={`translate(${x},${y + (1 - s) * 12})`} opacity={Math.min(1, s)}>
      <rect x={-6} y={-30} width={132} height={48} rx={10} fill="#0b1224" opacity={0.85} stroke={cor} strokeWidth={1.5} />
      <text x={6} y={-13} fill="#94a3b8" fontSize={11} letterSpacing={1}>{nome.toUpperCase()}</text>
      <text x={6} y={10} fill="#f8fafc" fontSize={21} fontWeight={700}>{n.toLocaleString("pt-BR")}{sufixo ? <tspan fontSize={11} fontWeight={400} fill="#94a3b8"> {sufixo}</tspan> : null}</text>
    </g>
  );
};

export const Rio: React.FC<{ d: Dados }> = ({ d }) => {
  const f = useCurrentFrame();
  const xs = Array.from({ length: 121 }, (_, i) => i * 8);
  const margem = (lado: number, folga: number) => xs.map((x) => `${x},${meio(x) + lado * (largura(d, x) / 2 + folga)}`);
  const leito = (folga: number) => `M${margem(-1, folga).join(" L")} L${margem(1, folga).reverse().join(" L")} Z`;
  const enchente = interpolate(f, [0, 75], [0, W], { ...preso, easing: Easing.inOut(Easing.quad) });
  return (
    <AbsoluteFill style={{ background: "radial-gradient(120% 100% at 30% 40%, #13213f 0%, #070b16 75%)", borderRadius: 14, fontFamily: "system-ui, sans-serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="100%">
        <defs>
          <linearGradient id="agua" x1="0" x2={W} y1="0" y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="#1d6fb8" /><stop offset="0.5" stopColor="#2491d6" /><stop offset="1" stopColor="#38bdf8" />
          </linearGradient>
          <clipPath id="ate"><rect x={0} y={0} width={enchente} height={H} /></clipPath>
        </defs>
        <g clipPath="url(#ate)">
          <path d={leito(16)} fill="#2f4a2c" opacity={0.55} />
          <path d={leito(6)} fill="#b8a06a" opacity={0.6} />
          <path d={leito(0)} fill="url(#agua)" />
          {[-0.3, -0.1, 0.12, 0.32].map((faixa, i) => (
            <path key={faixa} d={`M${xs.map((x) => `${x},${meio(x) + faixa * largura(d, x) + 2 * Math.sin(x / 23 + i)}`).join(" L")}`}
              fill="none" stroke="#e0f2fe" strokeWidth={1.6} strokeLinecap="round" opacity={0.45}
              strokeDasharray="22 46" strokeDashoffset={-f * (1.8 + i * 0.4)} />
          ))}
        </g>
        <Placa x={14} y={70} nome="Épicos" v={d.epicos} cor="#38bdf8" entra={4} />
        <Placa x={14} y={372} nome="Cards" v={d.cards} cor="#38bdf8" entra={10} />
        <Placa x={164} y={372} nome="A fazer" v={d.a_fazer} cor="#38bdf8" entra={20} />
        <Placa x={340} y={120} nome="Em dev" v={d.dev} cor="#f59e0b" entra={34} />
        <Placa x={560} y={120} nome="QA" v={d.qa} sufixo="entregas" cor="#818cf8" entra={50} />
        <Placa x={810} y={120} nome="Prod" v={d.prod} sufixo="entregas" cor="#34d399" entra={66} />
        <Placa x={640} y={330} nome="Recusadas" v={d.recusadas} cor="#f87171" entra={80} />
      </svg>
    </AbsoluteFill>
  );
};
