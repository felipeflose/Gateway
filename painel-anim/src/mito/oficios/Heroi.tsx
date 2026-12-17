import React from "react";
import { LINHA, OURO } from "../Palco";
import { entre, type Pt } from "../cinema";
import { cotovelo } from "../socrates/Detetive";

// Personagem de primeiro plano dos guardiões, no traço do Sócrates e do Prometeu: braço com cotovelo de verdade, rosto
// que atua e roupa trocável. Origem nos pés, ~250 de altura.

export type Traje = {
  manto: string; pele?: string; cabelo: string; estilo?: "curto" | "longo" | "coque"; barba?: boolean; nu?: boolean; tunica?: string;
  cabeca?: "louro" | "raios" | "estrelas" | "petaso" | "diadema" | "espigas" | "elmo" | "veu" | "chamas"; cemOlhos?: boolean;
};
export type Atuacao = { mao: Pt; maoE: Pt; testa: number; boca: number; inclina: number; olhar: number; feliz?: boolean; dorme?: boolean };

const escurece = (hex: string, k = 0.62) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("");

/** `L`: tamanho do braço e do antebraço (a oficina estica um pouco para a mão chegar na ferramenta). */
export const Braco: React.FC<{ o: Pt; h: Pt; pele: string; ouro: boolean; L?: [number, number] }> = ({ o, h, pele, ouro, L = [56, 54] }) => {
  const b = cotovelo(o, h, 1, L[0], L[1]), d = `M${o.x},${o.y} L${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`, p = { x: entre(b.c.x, b.h.x, 0.7), y: entre(b.c.y, b.h.y, 0.7) };
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      <path d={d} stroke={LINHA} strokeWidth={24} /><path d={d} stroke={pele} strokeWidth={17} />
      <path d={`M${o.x},${o.y + 6} L${b.c.x},${b.c.y + 5}`} stroke="#000" strokeWidth={4.5} opacity={0.16} />
      {ouro ? <g><circle cx={p.x} cy={p.y} r={11.5} fill={OURO} stroke={LINHA} strokeWidth={3} /><circle cx={p.x} cy={p.y} r={5} fill={escurece(OURO, 0.8)} /></g> : null}
      <circle cx={b.h.x} cy={b.h.y} r={12} fill={pele} stroke={LINHA} strokeWidth={3.2} />
    </g>
  );
};

const Enfeite: React.FC<{ q: Traje["cabeca"]; f: number }> = ({ q, f }) => {
  const c = { stroke: LINHA, strokeWidth: 2.6, strokeLinejoin: "round" as const };
  switch (q) {
    case "louro": return <g>{Array.from({ length: 11 }, (_, k) => { const a = Math.PI * (1.08 + k * 0.084); return <ellipse key={k} cx={Math.cos(a) * 30} cy={-5 + Math.sin(a) * 24} rx={10} ry={4.4} fill={k % 2 ? "#4d9b4f" : "#79b956"} {...c} strokeWidth={1.8} transform={`rotate(${(a * 180) / Math.PI + (k < 5.5 ? 60 : 120)} ${Math.cos(a) * 30} ${-5 + Math.sin(a) * 24})`} />; })}</g>;
    case "raios": return <g>{Array.from({ length: 7 }, (_, k) => { const a = Math.PI * (1.14 + k * 0.12), r = 50 + (k % 2) * 8 + Math.sin(f / 7 + k) * 2; return <polygon key={k} points={`${Math.cos(a - 0.1) * 29},${-4 + Math.sin(a - 0.1) * 27} ${Math.cos(a) * r},${-4 + Math.sin(a) * r} ${Math.cos(a + 0.1) * 29},${-4 + Math.sin(a + 0.1) * 27}`} fill={OURO} {...c} />; })}</g>;
    case "estrelas": return <g><path d="M-29,-12 Q0,-30 29,-12" fill="none" stroke={OURO} strokeWidth={5} />{[-24, -9, 9, 24].map((x, k) => <text key={x} x={x} y={-24 - (k % 3 ? 10 : 0) + Math.sin(f / 13 + k) * 2} textAnchor="middle" fontSize={19} fill={OURO} stroke={LINHA} strokeWidth={1} opacity={0.6 + 0.4 * Math.abs(Math.sin(f / 11 + k))}>★</text>)}</g>;
    case "petaso": return <g>{[-1, 1].map((d) => <path key={d} d={`M${d * 24},-26 q${d * 18},${-26 + Math.sin(f / 3) * 7} ${d * 40},-12 q${-d * 8},2 ${-d * 12},8 q${-d * 8},0 ${-d * 14},8 Z`} fill="#fff" {...c} />)}<path d="M-23,-18 C-22,-50 22,-50 23,-18 Z" fill="#d9a441" {...c} /><path d="M-42,-14 Q0,-30 42,-14 Q0,-6 -42,-14 Z" fill="#b8822b" {...c} /></g>;
    case "diadema": return <g><path d="M-28,-14 Q0,-30 28,-14 L24,-22 Q0,-38 -24,-22 Z" fill={OURO} {...c} /><circle cy={-28} r={5} fill="#ef4444" {...c} strokeWidth={2} /></g>;
    case "espigas": return <g>{[-26, -15, -4, 8, 19, 28].map((x, k) => <g key={x} transform={`translate(${x} ${-16 - (3 - Math.abs(k - 2.5)) * 4}) rotate(${(k - 2.5) * 17 + Math.sin(f / 16 + k) * 3})`}>{[0, 1, 2, 3].map((j) => <ellipse key={j} cx={j % 2 ? 3.4 : -3.4} cy={-j * 6} rx={3.6} ry={6} fill="#eab308" stroke={LINHA} strokeWidth={1.4} />)}</g>)}<circle cx={-20} cy={-13} r={5} fill="#dc2626" {...c} strokeWidth={1.8} /><circle cx={20} cy={-13} r={5} fill="#dc2626" {...c} strokeWidth={1.8} /></g>;
    case "elmo": return <g><path d="M-18,-30 C-34,-70 10,-84 36,-40 C22,-52 4,-50 -4,-34 Z" fill="#e2e8f0" {...c} /><path d="M-31,4 C-36,-46 36,-46 31,4 L24,4 C22,-10 12,-14 0,-14 C-12,-14 -22,-10 -24,4 Z" fill={OURO} {...c} strokeWidth={3} /><path d="M-19,-24 Q-10,-33 2,-33" fill="none" stroke="#fff7d6" strokeWidth={3.5} strokeLinecap="round" /></g>;
    case "chamas": return <g>{[-26, -13, 0, 13, 26].map((x, k) => { const h = 20 + (k % 2) * 8 + Math.sin(f / 4 + k * 1.3) * 5; return <path key={x} d={`M${x - 11},-16 Q${x - 9},${-22 - h * 0.6} ${x + Math.sin(f / 5 + k) * 4},${-24 - h} Q${x + 10},${-20 - h * 0.5} ${x + 11},-16 Z`} fill="#f97316" {...c} />; })}</g>;
    case "veu": return <path d="M-30,6 C-40,-48 40,-48 30,6 C26,-16 14,-20 0,-20 C-14,-20 -26,-16 -30,6 Z" fill="#fff3da" {...c} strokeWidth={3} />;
    default: return null;
  }
};

type Rosto = Pick<Atuacao, "testa" | "boca" | "olhar" | "feliz" | "dorme">;
/** Só a cabeça, com o centro em 0,0 (~64 de largura). */
export const Cabeca: React.FC<{ f: number; tr: Traje; a: Rosto }> = ({ f, tr, a }) => {
  const pele = tr.pele ?? "#f1c9a0", cab2 = escurece(tr.cabelo, 0.72), vento = Math.sin(f / 13) * 3, pisca = a.dorme || f % 127 < 5, longo = tr.estilo === "longo" || tr.estilo === "coque";
  const c = { stroke: LINHA, strokeWidth: 4, strokeLinejoin: "round" as const };
  return (
    <g>
        {tr.estilo === "coque" ? <circle cx={-26} cy={-20} r={15} fill={tr.cabelo} {...c} strokeWidth={3} /> : null}
        <ellipse cy={-4} rx={32} ry={29} fill={tr.cabelo} {...c} strokeWidth={3} />
        <path d={longo ? "M-24,-8 Q-12,-24 3,-14 Q16,-26 25,-8 L24,8 Q16,28 1,30 Q-16,28 -24,8 Z" : "M-25,-12 Q-14,-24 2,-18 Q16,-24 26,-12 L26,9 Q0,34 -25,9 Z"} fill={pele} stroke={LINHA} strokeWidth={3} />
        {longo ? <path d="M-30,-2 C-28,-34 -4,-36 3,-14 C10,-36 30,-30 31,-2 C24,-14 14,-19 3,-14 C-10,-19 -22,-14 -30,-2 Z" fill={tr.cabelo} {...c} strokeWidth={2.6} /> : <path d="M-18,-24 q8,-8 16,-2 M4,-27 q10,-4 16,4" stroke={cab2} strokeWidth={3} fill="none" strokeLinecap="round" />}
        {tr.barba ? <path d={`M-27,0 C-28,24 -18,${38 + a.boca * 6} ${1 + vento * 0.4},${43 + a.boca * 7} C20,${38 + a.boca * 6} 29,24 27,0 C20,12 10,9 1,9 C-8,9 -19,12 -27,0 Z`} fill={tr.cabelo} {...c} strokeWidth={3} /> : null}
        {tr.barba ? <path d="M-11,27 q3,8 0,12 M3,29 q3,7 1,13 M15,25 q0,7 -3,11" stroke={cab2} strokeWidth={2.6} fill="none" strokeLinecap="round" /> : <g fill="#f87171" opacity={0.32}><circle cx={-15} cy={9} r={5} /><circle cx={17} cy={9} r={5} /></g>}
        {a.boca > 0.08 ? <ellipse cx={2} cy={17} rx={6.5} ry={1.8 + a.boca * 6} fill="#5a0f1e" stroke={LINHA} strokeWidth={2.3} /> : <path d={a.feliz ? "M-7,14 Q2,24 11,14" : "M-4,17 h12"} fill="none" stroke={tr.barba ? pele : LINHA} strokeWidth={2.8} strokeLinecap="round" />}
        {[-1, 1].map((d) => <g key={d}>
          {pisca ? <line x1={d * 11 - 5} y1={-3} x2={d * 11 + 7} y2={-3} stroke={LINHA} strokeWidth={3.2} strokeLinecap="round" />
            : a.feliz ? <path d={`M${d * 11 - 5},-2 q6,-8 12,0`} fill="none" stroke={LINHA} strokeWidth={3} strokeLinecap="round" />
            : <g><ellipse cx={d * 11 + 1} cy={-3} rx={6.4} ry={5.6 + Math.max(0, a.testa) * 2} fill="#fff" stroke={LINHA} strokeWidth={2} /><circle cx={d * 11 + 1 + a.olhar * 3} cy={-3} r={3.1} fill={LINHA} />
                {longo ? <path d={`M${d * 11 + 1 + d * 5},-7 l${d * 5},-3`} stroke={LINHA} strokeWidth={2.4} strokeLinecap="round" /> : null}</g>}
          <line x1={d * 4 + 1} y1={-13 - Math.max(0, a.testa) * 4 + Math.min(0, a.testa) * -3} x2={d * 20} y2={-14 - Math.max(0, a.testa) * 4 + Math.min(0, a.testa) * 4} stroke={cab2} strokeWidth={longo ? 3.6 : 5.6} strokeLinecap="round" />
        </g>)}
        <path d="M2,-2 q6,7 1,9 q-4,1 -5,-2" fill="none" stroke={LINHA} strokeWidth={2.3} strokeLinecap="round" />
        <Enfeite q={tr.cabeca} f={f} />
    </g>
  );
};

/** Busto: cabeça, ombros e manto. Centro da cabeça em 0,0; ombros até y = 62. */
export const Busto: React.FC<{ f: number; tr: Traje; a: Rosto }> = ({ f, tr, a }) => {
  const pele = tr.pele ?? "#f1c9a0", c = { stroke: LINHA, strokeWidth: 4, strokeLinejoin: "round" as const };
  return (
    <g>
      {tr.estilo === "longo" ? <path d="M-30,-2 C-50,20 -50,48 -42,60 H42 C50,48 50,20 32,-2 Z" fill={tr.cabelo} {...c} strokeWidth={3} /> : null}
      <path d="M-46,62 Q-46,40 -14,36 H16 Q46,40 48,62 Z" fill={tr.nu ? pele : tr.tunica ?? "#f3ead6"} {...c} /><path d="M-46,62 Q-46,40 -14,36 Q0,52 28,62 Z" fill={tr.manto} {...c} /><circle cx={-30} cy={46} r={6} fill={OURO} {...c} strokeWidth={2.4} />
      <rect x={-9} y={22} width={20} height={18} fill={pele} {...c} strokeWidth={3} />
      <g transform={`translate(0 ${Math.sin(f / 16) * 1.4}) rotate(${a.olhar * 4})`}><Cabeca f={f} tr={tr} a={a} /></g>
    </g>
  );
};

export const Heroi: React.FC<{ f: number; tr: Traje; a: Atuacao; naMao?: React.ReactNode; atras?: React.ReactNode; /** quem chama desenha os braços */ semBracos?: boolean }> = ({ f, tr, a, naMao, atras, semBracos }) => {
  const pele = tr.pele ?? "#f1c9a0", m2 = escurece(tr.manto), resp = Math.sin(f / 16) * 1.8, vento = Math.sin(f / 13) * 3;
  const OD: Pt = { x: 40, y: -148 }, mao = cotovelo(OD, a.mao, 1, 56, 54).h;
  const c = { stroke: LINHA, strokeWidth: 4, strokeLinejoin: "round" as const };
  return (
    <g transform={`rotate(${a.inclina} 0 -10)`}>
      {atras}
      {tr.estilo === "longo" ? <path d={`M-30,-206 C-58,-170 -56,-120 ${-46 + vento},-92 C-20,-84 20,-84 ${48 + vento},-94 C56,-126 56,-172 32,-206 Z`} fill={tr.cabelo} {...c} strokeWidth={3.5} /> : null}
      {semBracos ? null : <Braco o={{ x: -38, y: -147 }} h={a.maoE} pele={pele} ouro={!tr.nu} />}
      {/* corpo */}
      <path d={`M-44,-160 Q0,-172 46,-160 L${50 + vento},4 L${-50 + vento},4 Z`} fill={tr.nu ? pele : tr.tunica ?? "#f3ead6"} {...c} />
      {tr.nu ? <path d="M-24,-134 q13,12 25,0 q13,12 25,0 M1,-130 V-90 M-11,-110 h24" fill="none" stroke="#000" strokeOpacity={0.25} strokeWidth={3.5} strokeLinecap="round" /> : null}
      <path d={tr.nu ? `M-46,-162 L-14,-168 L44,-86 L${56 + vento},4 L${-54 + vento},4 L-44,-84 L2,-84 Z` : `M-46,-160 Q-26,-171 -6,-165 C8,-130 32,-112 49,-92 L${56 + vento},4 L${-56 + vento},4 Z`} fill={tr.manto} {...c} />
      <path d={`M-30,-160 C-16,-120 14,-96 ${50 + vento},-76 M-40,-142 C-32,-100 2,-66 ${53 + vento},-48 M${-28 + vento},-70 V2 M${4 + vento},-56 V2 M${32 + vento},-44 V2`} fill="none" stroke={m2} strokeWidth={3.8} strokeLinecap="round" />
      <path d={`M${-55 + vento},-3 H${55 + vento}`} stroke={OURO} strokeWidth={4} strokeDasharray="7 4" />
      <circle cx={-32} cy={-156} r={8.5} fill={OURO} {...c} strokeWidth={2.8} />
      {tr.cemOlhos ? [[-18, -118], [18, -88], [-30, -78], [2, -62], [-34, -40], [30, -38], [-4, -26]].map(([x, y], k) => { const fecha = (f + k * 41) % 132 < 7; return <g key={k} transform={`translate(${x + vento * 0.5} ${y})`}><ellipse rx={10} ry={fecha ? 1.5 : 7} fill="#fff" stroke={LINHA} strokeWidth={2.4} />{fecha ? null : <circle cx={a.olhar * 3.5} r={3.6} fill="#059669" stroke={LINHA} strokeWidth={1.4} />}</g>; }) : null}
      <rect x={-10} y={-180} width={22} height={21} fill={pele} {...c} strokeWidth={3} />
      {/* cabeça */}
      <g transform={`translate(${3 + a.inclina * 0.4} ${-204 + resp}) rotate(${a.olhar * 4 - a.inclina * 0.5})`}><Cabeca f={f} tr={tr} a={a} /></g>
      {semBracos ? null : <Braco o={OD} h={a.mao} pele={pele} ouro={!tr.nu} />}
      {naMao ? <g transform={`translate(${mao.x} ${mao.y})`}>{naMao}</g> : null}
    </g>
  );
};
