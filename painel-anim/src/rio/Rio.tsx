import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export type Dados = { epicos: number; cards: number; a_fazer: number; dev: number; feitos: number; qa: number; prod: number; recusadas: number };
export const W = 960, H = 420;
type P = [number, number];
type Curva = [P, P, P, P];
type Braco = { id: string; p: Curva; w: number; cor: string; entra: number };

// cada braço é uma curva de Bézier; a largura é proporcional à quantidade
const bracos = (d: Dados): Braco[] => {
  const prod = d.qa ? (d.feitos * d.prod) / d.qa : 0;
  const b = (id: string, p: Curva, v: number, cor: string, entra: number): Braco =>
    ({ id, p, w: Math.max(4, Math.round((120 * v) / (d.cards || 1))), cor, entra });
  return [
    b("nascente", [[0, 210], [70, 210], [130, 210], [200, 210]], d.cards, "#38bdf8", 0),
    b("a_fazer", [[195, 210], [310, 210], [320, 80], [450, 80]], d.a_fazer, "#64748b", 18),
    b("tronco", [[195, 210], [290, 210], [320, 265], [420, 265]], d.dev + d.feitos, "#3b82f6", 18),
    b("dev", [[415, 265], [490, 265], [500, 370], [590, 370]], d.dev, "#f59e0b", 36),
    b("qa", [[415, 265], [510, 265], [530, 210], [645, 210]], d.feitos, "#818cf8", 36),
    b("prod", [[640, 210], [730, 210], [790, 210], [960, 210]], prod, "#34d399", 54),
  ];
};

const ponto = (p: Curva, t: number): P => {
  const u = 1 - t, k = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
  return [0, 1].map((i) => k.reduce((s, c, j) => s + c * p[j][i], 0)) as P;
};
const caminho = ([a, b, c, e]: Curva) => `M${a} C${b} ${c} ${e}`;
const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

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
  return (
    <AbsoluteFill style={{ background: "radial-gradient(120% 100% at 30% 40%, #13213f 0%, #070b16 75%)", borderRadius: 14, fontFamily: "system-ui, sans-serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="100%">
        {bracos(d).map((b, i) => {
          const cheio = interpolate(f, [b.entra, b.entra + 30], [0, 1], { ...preso, easing: Easing.inOut(Easing.quad) });
          return (
            <g key={b.id} opacity={cheio > 0 ? 1 : 0}>
              <path d={caminho(b.p)} pathLength={1} fill="none" stroke={b.cor} strokeWidth={b.w + 14} opacity={0.14} strokeDasharray={`${cheio} 1`} />
              <path d={caminho(b.p)} pathLength={1} fill="none" stroke={b.cor} strokeWidth={b.w} opacity={0.78} strokeDasharray={`${cheio} 1`} />
              {Array.from({ length: Math.round(5 + b.w / 4) }, (_, g, ) => {
                const total = Math.round(5 + b.w / 4);
                const t = (((f * (0.006 + (g % 3) * 0.0015) + g / total) % 1) + 1) % 1;
                if (t > cheio) return null;
                const [x, y] = ponto(b.p, t), fora = (((g * 37 + i * 11) % 100) / 100 - 0.5) * b.w * 0.8;
                return <circle key={g} cx={x} cy={y + fora + Math.sin(f / 7 + g) * 1.5} r={1.4 + (g % 3) * 0.7} fill="#fff" opacity={0.75 * Math.sin(Math.PI * t)} />;
              })}
            </g>
          );
        })}
        <Placa x={14} y={118} nome="Épicos" v={d.epicos} cor="#38bdf8" entra={4} />
        <Placa x={60} y={318} nome="Cards" v={d.cards} cor="#38bdf8" entra={14} />
        <Placa x={476} y={86} nome="A fazer" v={d.a_fazer} cor="#64748b" entra={40} />
        <Placa x={614} y={376} nome="Em dev" v={d.dev} cor="#f59e0b" entra={58} />
        <Placa x={570} y={158} nome="QA" v={d.qa} sufixo="entregas" cor="#818cf8" entra={62} />
        <Placa x={790} y={158} nome="Prod" v={d.prod} sufixo="entregas" cor="#34d399" entra={76} />
        <Placa x={718} y={272} nome="Recusadas" v={d.recusadas} cor="#f87171" entra={84} />
      </svg>
    </AbsoluteFill>
  );
};
