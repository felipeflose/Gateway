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
  // um rio só: cards deságuam no lago "a fazer", que deságua em dev, que segue para QA e prod
  return [
    b("nascente", [[0, 200], [70, 200], [150, 200], [230, 200]], d.cards, "#38bdf8", 0),
    b("tronco", [[230, 200], [320, 200], [370, 200], [460, 200]], d.dev + d.feitos, "#3b82f6", 20),
    b("qa", [[460, 200], [540, 200], [600, 200], [680, 200]], d.feitos, "#818cf8", 40),
    b("prod", [[680, 200], [760, 200], [840, 200], [960, 200]], prod, "#34d399", 60),
    b("recusadas", [[680, 200], [740, 200], [740, 330], [820, 340]], d.feitos - prod, "#f87171", 60),
  ];
};

const ponto = (p: Curva, t: number): P => {
  const u = 1 - t, k = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
  return [0, 1].map((i) => k.reduce((s, c, j) => s + c * p[j][i], 0)) as P;
};
// água parada vira lago: o tamanho acompanha a quantidade
const Lago: React.FC<{ x: number; v: number; total: number; cor: string; entra: number }> = ({ x, v, total, cor, entra }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig();
  const s = spring({ frame: f - entra, fps, config: { damping: 12 } });
  const r = s * Math.max(14, 105 * Math.sqrt(v / (total || 1)));
  return (
    <g>
      {[0, 1, 2].map((k) => {
        const onda = ((f + k * 30) % 90) / 90;
        return <ellipse key={k} cx={x} cy={200} rx={r * (1 + onda * 0.25)} ry={r * 0.72 * (1 + onda * 0.25)} fill="none" stroke={cor} strokeWidth={2} opacity={0.5 * (1 - onda) * s} />;
      })}
      <ellipse cx={x} cy={200} rx={r} ry={r * 0.72} fill={cor} opacity={0.92} />
    </g>
  );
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
        <Lago x={230} v={d.a_fazer} total={d.cards} cor="#475569" entra={18} />
        <Lago x={460} v={d.dev} total={d.cards} cor="#d97706" entra={36} />
        <Placa x={14} y={70} nome="Épicos" v={d.epicos} cor="#38bdf8" entra={4} />
        <Placa x={14} y={340} nome="Cards" v={d.cards} cor="#38bdf8" entra={10} />
        <Placa x={170} y={340} nome="A fazer" v={d.a_fazer} cor="#64748b" entra={24} />
        <Placa x={400} y={340} nome="Em dev" v={d.dev} cor="#f59e0b" entra={42} />
        <Placa x={560} y={110} nome="QA" v={d.qa} sufixo="entregas" cor="#818cf8" entra={56} />
        <Placa x={790} y={110} nome="Prod" v={d.prod} sufixo="entregas" cor="#34d399" entra={70} />
        <Placa x={822} y={348} nome="Recusadas" v={d.recusadas} cor="#f87171" entra={84} />
      </svg>
    </AbsoluteFill>
  );
};
