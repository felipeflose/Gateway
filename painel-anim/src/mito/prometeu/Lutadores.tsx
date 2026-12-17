import React from "react";
import { LINHA, OURO, PX, SANS } from "../Palco";
import { entre, fase, freia, type Pt } from "../cinema";
import { cotovelo } from "../socrates/Detetive";
import type { Arma } from "./dados";

// Quem vive no coliseu: Prometeu e a águia na tribuna, os modelos gladiadores e os golens (um por prova).
// Origem sempre nos pés, y para cima negativo. Tudo é função do quadro.

const PELE = "#e8b48a", PELE_S = "#b97c52", AÇO = "#dbe4ee", AÇO_S = "#8fa0b5", BRONZE = "#d08a3c", BRONZE_S = "#8f5520", MADEIRA = "#7a4a20";
const CORES = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c", "#0891b2", "#db2777", "#ca8a04"];
/** Cor do penacho pela família do modelo (qwen, phi, gemma…): a mesma família tem sempre a mesma cor. */
export const corDe = (modelo: string) => {
  const fam = modelo.split(/[\d:.]/)[0];
  return CORES[Array.from(fam).reduce((s, c) => (s * 31 + c.charCodeAt(0)) % 997, 7) % CORES.length];
};

export const Fogo: React.FC<{ f: number; s?: number; semente?: number }> = ({ f, s = 1, semente = 0 }) => (
  <g transform={`scale(${s})`}>
    {["#dc2626", "#f97316", "#fbbf24", "#fef9c3"].map((c, k) => {
      const w = 22 - k * 5.4, h = (62 - k * 14) * (1 + 0.1 * Math.sin(f / 2.7 + k + semente)), b = Math.sin(f / 4 + k * 0.8 + semente) * w * 0.5;
      return <path key={k} d={`M0,3 C${w * 1.2},0 ${w},${-h * 0.45} ${b},${-h} C${-w * 0.5},${-h * 0.6} ${-w * 1.3},${-h * 0.2} 0,3 Z`} fill={c} />;
    })}
    {[0, 1, 2].map((k) => { const t = ((f + k * 13 + semente * 7) % 38) / 38; return <circle key={k} cx={Math.sin(k * 4 + f / 9) * 12} cy={-40 - t * 52} r={2.6 * (1 - t)} fill="#fde047" />; })}
  </g>
);

// ---------------------------------------------------------------- armas (o punho fica em 0,0; a lâmina sobe)
export const NaMao: React.FC<{ a: Arma; f: number; puxa: number }> = ({ a, f, puxa }) => {
  const c = { stroke: LINHA, strokeWidth: 3, strokeLinejoin: "round" as const };
  const cabo = (h: number, base = 14) => <rect x={-3.5} y={-h} width={7} height={h + base} rx={2} fill={MADEIRA} {...c} />;
  switch (a) {
    case "martelo": return <g>{cabo(58)}<rect x={-27} y={-86} width={54} height={32} rx={4} fill={BRONZE} {...c} /><rect x={-27} y={-64} width={54} height={10} fill={BRONZE_S} /><rect x={-6} y={-90} width={12} height={40} fill={OURO} {...c} /></g>;
    case "machado": return <g>{cabo(80)}<path d="M2,-76 Q40,-88 38,-50 Q36,-34 2,-46 Z" fill={AÇO} {...c} /><path d="M-2,-76 Q-40,-88 -38,-50 Q-36,-34 -2,-46 Z" fill={AÇO_S} {...c} /></g>;
    case "lanca": return <g>{cabo(84, 34)}<polygon points="0,-118 11,-88 0,-80 -11,-88" fill={AÇO} {...c} /></g>;
    case "cajado": return <g>{cabo(74, 30)}<circle cy={-86} r={13 + Math.sin(f / 5) * 1.5} fill="#c084fc" {...c} /><circle cx={-4} cy={-90} r={4} fill="#fff" /></g>;
    case "adaga": return <g><polygon points="-6,-6 6,-6 3,-44 0,-50 -3,-44" fill={AÇO} {...c} /><rect x={-11} y={-9} width={22} height={6} rx={2} fill={OURO} {...c} /></g>;
    case "arco": return <g transform="rotate(90)"><path d="M-44,10 Q0,-42 44,10" fill="none" stroke={LINHA} strokeWidth={10} strokeLinecap="round" /><path d="M-44,10 Q0,-42 44,10" fill="none" stroke={BRONZE} strokeWidth={5} strokeLinecap="round" />
      <path d={`M-44,10 L0,${10 + puxa * 24} L44,10`} fill="none" stroke="#fff" strokeWidth={1.8} />{puxa > 0.05 ? <path d={`M0,${10 + puxa * 24} V-34 M-5,-28 L0,-38 L5,-28`} stroke={LINHA} strokeWidth={3} fill="none" /> : null}</g>;
    default: return <g><polygon points="-7,-8 7,-8 6,-66 0,-78 -6,-66" fill={AÇO} {...c} /><line x1={0} y1={-12} x2={0} y2={-62} stroke={AÇO_S} strokeWidth={2.5} /><rect x={-16} y={-11} width={32} height={7} rx={3} fill={OURO} {...c} /></g>;
  }
};

export type Luta = {
  /** graus da arma: 18 descanso, -110 no alto, 92 no golpe */ ang: number;
  passo: number; puxa: number;
  /** 0 de pé .. 1 no chão */ queda: number;
  festa: number;
};
export const DE_PE: Luta = { ang: 18, passo: 0, puxa: 0, queda: 0, festa: 0 };

/** Gladiador olhando para a direita, ~150 de altura na escala 1. */
export const Gladiador: React.FC<{ f: number; arma: Arma; cor: string; l: Luta }> = ({ f, arma, cor, l }) => {
  const c = { stroke: LINHA, strokeWidth: 3.5, strokeLinejoin: "round" as const };
  const resp = Math.sin(f / 9) * 1.4, perna = Math.sin(l.passo) * 15, pulo = -Math.abs(Math.sin(f / 4)) * 12 * l.festa - Math.abs(Math.cos(l.passo)) * (l.passo ? 3 : 0);
  const capa = Math.sin(f / 7) * 6 + (l.passo ? 14 : 0), ang = entre(l.ang, -20 + Math.sin(f / 4) * 14, l.festa);
  return (
    <g transform={`translate(0 ${pulo}) rotate(${-84 * l.queda} -10 -8)`}>
      <path d={`M-8,-104 Q-46,-74 ${-42 - capa},-16 L${-16 - capa * 0.5},-12 L6,-60 Z`} fill={cor} {...c} />
      {[-1, 1].map((d) => (
        <g key={d} transform={`rotate(${-d * perna} ${d * 8} -44)`}>
          <rect x={d * 10 - 7} y={-46} width={14} height={42} rx={5} fill={PELE} {...c} />
          <rect x={d * 10 - 8} y={-28} width={16} height={20} rx={3} fill={BRONZE} {...c} />
          <path d={`M${d * 10 - 9},-7 h20 q7,1 6,7 h-26 Z`} fill={MADEIRA} {...c} />
        </g>
      ))}
      <g transform={`translate(0 ${resp})`}>
        {/* saiote, couraça */}
        {[-20, -10, 0, 10].map((x, k) => <rect key={x} x={x} y={-60} width={11} height={25 + (k % 2) * 3} fill={k % 2 ? cor : MADEIRA} {...c} strokeWidth={2.5} />)}
        <path d="M-24,-108 L24,-108 L20,-56 L-20,-56 Z" fill={BRONZE} {...c} />
        <path d="M6,-108 L24,-108 L20,-56 L8,-56 Z" fill={BRONZE_S} opacity={0.6} />
        <path d="M-14,-94 q8,8 14,0 q6,8 14,0 M0,-92 V-66 M-9,-76 h18" fill="none" stroke={BRONZE_S} strokeWidth={2.5} />
        {/* elmo coríntio com penacho da família */}
        <g transform={`translate(3 -128) rotate(${Math.sin(f / 19) * 3})`}>
          <path d={`M-20,4 C-38,-26 -16,-46 8,-38 C18,-35 20,-28 18,-22 C4,-30 -8,-22 -14,6 Z`} fill={cor} {...c} />
          <path d="M-18,18 L-20,-4 C-19,-24 18,-26 20,-4 L20,4 L8,6 L10,20 L-4,20 Z" fill={BRONZE} {...c} />
          <path d="M0,-4 L19,-4 L16,3 L4,3 Z" fill="#1a0e08" stroke={LINHA} strokeWidth={2} />
          {f % 110 < 4 || l.queda > 0.8 ? null : <circle cx={12} cy={-0.5} r={2.6} fill="#fde047" />}
        </g>
        {/* escudo na mão de trás */}
        <g transform={`translate(${16 - l.queda * 8} -78)`}><circle r={21} fill={cor} {...c} /><circle r={13} fill={OURO} {...c} strokeWidth={2.5} /><circle r={4} fill={cor} stroke={LINHA} strokeWidth={2} /></g>
        {/* braço da arma */}
        <g transform={`translate(-14 -100) rotate(${ang})`}>
          <line x1={0} y1={0} x2={30} y2={-2} stroke={LINHA} strokeWidth={18} strokeLinecap="round" /><line x1={0} y1={0} x2={30} y2={-2} stroke={PELE} strokeWidth={11} strokeLinecap="round" />
          <g transform="translate(34 -2)"><g transform={arma === "lanca" ? "rotate(58)" : ""}><NaMao a={arma} f={f} puxa={l.puxa} /></g><circle r={8} fill={PELE} stroke={LINHA} strokeWidth={3} /></g>
          <circle r={11} fill={BRONZE} {...c} />
        </g>
      </g>
      {l.queda > 0.9 ? [0, 1, 2].map((k) => <text key={k} transform={`rotate(84) translate(${-120 + Math.cos(f / 8 + k * 2.1) * 26} ${-40 + Math.sin(f / 8 + k * 2.1) * 8})`} fontSize={15} fill={OURO} stroke={LINHA} strokeWidth={0.8}>★</text>) : null}
    </g>
  );
};

// ---------------------------------------------------------------- golem
// x, y do centro de cada bloco, largura, altura
const BLOCOS: [number, number, number, number][] = [[-25, -17, 36, 34], [25, -17, 36, 34], [-24, -68, 50, 70], [24, -68, 50, 70], [-64, -92, 30, 36], [64, -92, 30, 36], [-70, -54, 38, 38], [70, -54, 38, 38], [0, -124, 54, 44]];
const RACHAS = ["M-30,-100 l14,16 l-8,14 l16,18", "M34,-96 l-16,20 l10,12 l-14,20", "M-8,-142 l6,14 l-8,12", "M-34,-48 l18,-6 l6,14", "M4,-100 l-6,26 l12,10 l-8,26"];
export type EstadoGolem = {
  /** 0..1: quanto já rachou */ dano: number;
  /** quadros desde que se partiu; negativo = inteiro */ partiu: number;
  /** quadros desde o último golpe recebido */ golpe: number;
  /** 0..1 soco; */ soco: number;
  /** 0..1 braços para cima */ vence: number;
  dorme?: boolean;
};
/** Golem da prova, virado para `lado` (-1 esquerda). Runa no peito = o assunto da prova. */
export const Golem: React.FC<{ f: number; runa: string; lado: number; e: EstadoGolem }> = ({ f, runa, lado, e }) => {
  const q = e.partiu, inteiro = q < 0, recuo = e.golpe >= 0 && e.golpe < 12 ? (1 - e.golpe / 12) * 9 * -lado : 0;
  const resp = Math.sin(f / 15) * 1.8, flash = e.golpe >= 0 && e.golpe < 3;
  const boca = e.vence > 0.2 ? 5 + Math.abs(Math.sin(f / 4)) * 5 : 2.5;
  return (
    <g transform={`translate(${inteiro ? recuo : 0} 0)`}>
      <ellipse cy={1} rx={78} ry={9} fill="#000" opacity={inteiro ? 0.28 : 0.28 * (1 - fase(q, 0, 20))} />
      {BLOCOS.map(([x, y, w, h], k) => {
        let px = x, py = y + (k > 1 ? resp : 0), g = 0;
        if (inteiro) {
          const braco = k >= 4 && k <= 7, punho = k === 6 || k === 7, frente = Math.sign(x) === lado;
          if (braco) { py -= e.vence * (punho ? 96 + Math.sin(f / 4) * 8 : 22); px += punho ? -Math.sign(x) * e.vence * 6 : 0; }
          if (punho && frente) { px += lado * e.soco * 46; py -= e.soco * 24; }
          if (e.dorme && k === 8) { py += 10; g = 7; }
        } else {                                            // cada pedra voa, cai e fica no chão
          const vx = x * 0.07 - lado * (1.4 + (k % 3)), vy = -5.5 - (k % 4) * 1.5 + y * 0.012, chao = -h * 0.36;
          let y1 = y + vy * q + 0.34 * q * q, d = q;
          if (y1 > chao) { const raiz = (-vy + Math.sqrt(Math.max(0, vy * vy - 4 * 0.34 * (y - chao)))) / 0.68; d = raiz + Math.min(8, q - raiz) * 0.4; y1 = chao; }
          px = x + vx * d; py = y1; g = d * (k % 2 ? 5 : -6);
        }
        const tom = flash ? "#fff" : k === 8 ? "#9aa3b5" : k % 2 ? "#78839a" : "#8b95aa", m = inteiro ? 1 : 0.78;
        return (
          <g key={k} transform={`translate(${px} ${py}) rotate(${g}) scale(${m})`}>
            <path d={`M${-w / 2 + 5},${-h / 2} L${w / 2 - 3},${-h / 2 + 2} L${w / 2},${h / 2 - 5} L${w / 2 - 6},${h / 2} L${-w / 2 + 2},${h / 2 - 1} L${-w / 2},${-h / 2 + 7} Z`} fill={tom} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
            <path d={`M${-w / 2 + 7},${-h / 2 + 5} h${w * 0.45}`} stroke="#c8d0de" strokeWidth={3} strokeLinecap="round" /><path d={`M${w / 2 - 8},${h / 2 - 5} l-${w * 0.3},0`} stroke="#4d576b" strokeWidth={4} />
            {k === 0 || k === 4 ? <path d={`M${-w / 2 + 3},${h * 0.1} q6,-7 12,0 t12,0`} stroke="#4ade80" strokeWidth={4} fill="none" opacity={0.7} /> : null}
            {k === 8 && inteiro ? (
              <g transform={`translate(${lado * 6} 0)`}>
                {[-11, 11].map((d) => e.dorme ? <line key={d} x1={d - 5} y1={0} x2={d + 5} y2={0} stroke={LINHA} strokeWidth={3} />
                  : <g key={d}><rect x={d - 6} y={-6} width={12} height={8} rx={2} fill={LINHA} /><rect x={d - 3 + lado * 1.5} y={-4.5} width={6} height={5} fill="#f97316" /><line x1={d - 7} y1={-9 + (d > 0 ? -3 : 3) * -1} x2={d + 7} y2={-9 + (d > 0 ? 3 : -3) * -1} stroke={LINHA} strokeWidth={4} /></g>)}
                <rect x={-10} y={9} width={20} height={boca} fill={LINHA} />
              </g>) : null}
          </g>
        );
      })}
      {inteiro ? <g transform={`translate(0 ${-66 + resp})`}>
        <rect x={-34} y={-15} width={68} height={27} rx={6} fill="#1f2937" stroke={LINHA} strokeWidth={3} />
        <text y={4} textAnchor="middle" fontFamily={PX} fontSize={runa.length > 4 ? 9 : 12} fill="#fdba74" opacity={0.75 + 0.25 * Math.sin(f / 8)}>{runa}</text>
      </g> : null}
      {inteiro ? RACHAS.map((d, k) => { const a = Math.min(1, Math.max(0, e.dano * 7.5 - k)); return a > 0 ? <path key={k} d={d} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - a} fill="none" stroke={LINHA} strokeWidth={4.5} strokeLinejoin="round" /> : null; }) : null}
      {!inteiro && q < 26 ? Array.from({ length: 12 }, (_, k) => { const a = k * 0.52, d = freia(fase(q, 0, 26)); return <circle key={k} cx={Math.cos(a) * (30 + d * 80)} cy={-66 + Math.sin(a) * (30 + d * 46)} r={18 * (1 - d * 0.7)} fill="#f7e3b8" opacity={1 - d} />; }) : null}
    </g>
  );
};

// ---------------------------------------------------------------- Prometeu
export type AtuacaoTita = { mao: Pt; maoE: Pt; testa: number; boca: number; inclina: number; olhar: number; chama: number; feliz?: boolean; dorme?: boolean };
const BracoNu: React.FC<{ o: Pt; h: Pt; lado: number; f: number }> = ({ o, h, lado, f }) => {
  const b = cotovelo(o, h, lado, 58, 56), d = `M${o.x},${o.y} L${b.c.x},${b.c.y} L${b.h.x},${b.h.y}`;
  const p = { x: entre(b.c.x, b.h.x, 0.74), y: entre(b.c.y, b.h.y, 0.74) };
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      <path d={d} stroke={LINHA} strokeWidth={29} /><path d={d} stroke={PELE} strokeWidth={21} />
      <path d={`M${o.x},${o.y + 7} L${b.c.x},${b.c.y + 6}`} stroke={PELE_S} strokeWidth={6} opacity={0.6} />
      {/* a algema que ele arrebentou, com os elos soltos */}
      <circle cx={p.x} cy={p.y} r={14} fill="#64748b" stroke={LINHA} strokeWidth={3} /><circle cx={p.x} cy={p.y} r={7} fill="#94a3b8" />
      {[0, 1, 2].map((k) => <ellipse key={k} cx={p.x + Math.sin(f / 10 + k * 0.5) * (2 + k * 2.4)} cy={p.y + 19 + k * 11} rx={4.5} ry={7} stroke={LINHA} strokeWidth={5} />)}
      {[0, 1, 2].map((k) => <ellipse key={k} cx={p.x + Math.sin(f / 10 + k * 0.5) * (2 + k * 2.4)} cy={p.y + 19 + k * 11} rx={4.5} ry={7} stroke="#94a3b8" strokeWidth={2.4} />)}
      <circle cx={b.h.x} cy={b.h.y} r={13} fill={PELE} stroke={LINHA} strokeWidth={3.5} />
    </g>
  );
};
/** Titã do fogo, ~260 de altura; a mão da frente carrega a chama. */
export const Prometeu: React.FC<{ f: number; a: AtuacaoTita }> = ({ f, a }) => {
  const resp = Math.sin(f / 15) * 2, vento = Math.sin(f / 12) * 3, pisca = f % 125 < 5 || a.dorme, OD: Pt = { x: 44, y: -152 };
  const mao = cotovelo(OD, a.mao, 1, 58, 56).h;
  const c = { stroke: LINHA, strokeWidth: 4, strokeLinejoin: "round" as const };
  return (
    <g transform={`rotate(${a.inclina} 0 -10)`}>
      <BracoNu o={{ x: -42, y: -150 }} h={a.maoE} lado={1} f={f + 20} />
      <path d={`M-50,-164 Q0,-178 52,-164 L40,-80 L-38,-80 Z`} fill={PELE} {...c} />
      <path d="M-26,-138 q14,13 27,0 q14,13 27,0 M1,-134 V-92 M-12,-112 h26 M-11,-99 h24" fill="none" stroke={PELE_S} strokeWidth={3.5} strokeLinecap="round" />
      {/* cicatriz da águia */}
      <path d="M18,-122 l16,10 M16,-114 l15,10" stroke="#b91c1c" strokeWidth={3} strokeLinecap="round" />
      <path d={`M-50,-166 L-18,-172 L42,-84 L${56 + vento},6 L${-52 + vento},6 L-42,-86 L4,-84 Z`} fill="#dc2626" {...c} />
      <path d={`M-30,-162 L22,-84 M${-22 + vento},-60 V4 M${6 + vento},-62 V4 M${32 + vento},-64 V4`} stroke="#7f1d1d" strokeWidth={3.5} fill="none" />
      <rect x={-45} y={-92} width={92} height={14} rx={4} fill={OURO} {...c} strokeWidth={3} />
      <circle cx={-36} cy={-158} r={10} fill={OURO} {...c} strokeWidth={3} />
      <rect x={-11} y={-182} width={24} height={20} fill={PELE} {...c} strokeWidth={3} />
      <g transform={`translate(${3 + a.inclina * 0.4} ${-208 + resp}) rotate(${a.olhar * 4 - a.inclina * 0.5})`}>
        {/* cabelo que pega fogo nas pontas */}
        {[-30, -16, 0, 16, 29].map((x, k) => { const h = 22 + (k % 2) * 8 + Math.sin(f / 4 + k * 1.3) * 5, t = Math.sin(f / 5 + k) * 5; return <g key={x}><path d={`M${x - 12},-14 Q${x - 10},${-24 - h * 0.6} ${x + t},${-26 - h} Q${x + 11},${-22 - h * 0.5} ${x + 12},-14 Z`} fill="#f97316" {...c} strokeWidth={3} /><path d={`M${x - 8},-14 Q${x - 6},${-22 - h * 0.3} ${x + t * 0.5},${-20 - h * 0.45} Q${x + 7},${-20 - h * 0.2} ${x + 8},-14 Z`} fill="#7c2d12" /></g>; })}
        <ellipse cy={-2} rx={33} ry={28} fill="#7c2d12" {...c} strokeWidth={3} />
        <path d="M-25,-12 Q-14,-25 2,-19 Q16,-25 27,-12 L27,10 Q0,36 -25,10 Z" fill={PELE} stroke={LINHA} strokeWidth={3} />
        <path d={`M-28,0 C-28,26 -18,${40 + a.boca * 6} ${1 + vento * 0.4},${45 + a.boca * 7} C20,${40 + a.boca * 6} 30,26 28,0 C20,13 10,9 1,9 C-8,9 -19,13 -28,0 Z`} fill="#7c2d12" {...c} strokeWidth={3} />
        <path d="M-10,28 q3,8 0,13 M3,29 q3,8 1,14" stroke="#f97316" strokeWidth={3} fill="none" strokeLinecap="round" />
        {a.boca > 0.08 ? <ellipse cx={3} cy={18} rx={8} ry={2 + a.boca * 7} fill="#450a0a" stroke={LINHA} strokeWidth={2.5} /> : <path d={a.feliz ? "M-7,16 Q3,26 13,16" : "M-5,18 h15"} fill="none" stroke={PELE} strokeWidth={3} strokeLinecap="round" />}
        {[-1, 1].map((d) => <g key={d}>
          {pisca ? <line x1={d * 12 - 5} y1={-5} x2={d * 12 + 7} y2={-5} stroke={LINHA} strokeWidth={3.5} strokeLinecap="round" />
            : <g><ellipse cx={d * 12 + 1} cy={-5} rx={6.6} ry={5.4 + Math.max(0, a.testa) * 2} fill="#fff" stroke={LINHA} strokeWidth={2} /><circle cx={d * 12 + 1 + a.olhar * 3} cy={-5} r={3.2} fill="#b45309" stroke={LINHA} strokeWidth={1.4} /></g>}
          <line x1={d * 4 + 1} y1={-14 - Math.max(0, a.testa) * 4 - Math.min(0, a.testa) * -3} x2={d * 21} y2={-15 - Math.max(0, a.testa) * 5 + Math.min(0, a.testa) * 4} stroke="#7c2d12" strokeWidth={6.5} strokeLinecap="round" />
        </g>)}
        <path d="M2,-5 q9,9 1,12 q-6,1 -6,-4" fill={PELE} stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
      </g>
      <BracoNu o={OD} h={a.mao} lado={1} f={f} />
      {a.chama > 0.02 ? <g transform={`translate(${mao.x} ${mao.y - 10})`}><circle cy={-18} r={42 + Math.sin(f / 5) * 4} fill="#fbbf24" opacity={0.18 * a.chama} /><Fogo f={f} s={0.95 * a.chama} /></g> : null}
    </g>
  );
};

/** A águia do mito: hoje assiste de camarote, mas não esqueceu o fígado dele. */
export const Aguia: React.FC<{ f: number; susto: number; bica: number }> = ({ f, susto, bica }) => {
  const c = { stroke: LINHA, strokeWidth: 3, strokeLinejoin: "round" as const }, asa = susto * (30 + Math.sin(f * 1.3) * 26), cab = Math.sin(f / 23) > 0.6 ? -1 : 1;
  const vira = bica > 0 ? -1 : cab;
  return (
    <g transform={`rotate(${-bica * 26})`}>
      <path d="M-10,-6 L-20,20 L-4,16 L6,20 L8,-6 Z" fill="#fef3c7" {...c} />
      <path d="M-16,-4 C-22,-34 -10,-48 4,-48 C20,-46 22,-18 12,-2 Z" fill="#6b3f1d" {...c} />
      <path d="M-8,-30 q5,5 9,0 M-9,-20 q6,5 11,0 M-6,-11 q5,4 9,0" stroke="#a36a35" strokeWidth={2.5} fill="none" />
      {[-1, 1].map((d) => <path key={d} d={`M${d * 10},-40 Q${d * 26},-30 ${d * 18},-4 Q${d * 8},-12 ${d * 8},-24 Z`} fill="#54300f" {...c} transform={`rotate(${-d * asa} ${d * 8} -38)`} />)}
      <g transform={`translate(3 -56) scale(${vira} 1)`}>
        <path d="M-13,12 C-17,-12 -4,-18 5,-14 C15,-10 14,6 9,14 Z" fill="#f8fafc" {...c} />
        <path d="M10,-6 q16,-1 14,13 q-5,-4 -13,-2 Z" fill="#f59e0b" {...c} strokeWidth={2.5} />
        <circle cx={5} cy={-3} r={susto > 0.3 ? 4.4 : 3} fill="#fde047" stroke={LINHA} strokeWidth={1.8} /><circle cx={6} cy={-3} r={1.4} fill={LINHA} /><path d="M-1,-9 L11,-6" stroke={LINHA} strokeWidth={3} />
      </g>
      <path d="M-5,0 v6 m-4,0 h8 M6,0 v6 m-4,0 h8" stroke="#f59e0b" strokeWidth={3.5} strokeLinecap="round" />
    </g>
  );
};

/** Nome do modelo e da arma, em cima da cabeça. */
export const Etiqueta: React.FC<{ nome: string; cor: string; arma: string }> = ({ nome, cor, arma }) => {
  const w = Math.max(nome.length * 6.7 + 18, arma.length * 5 + 18, 78), h = arma ? 29 : 18;
  return (
    <g>
      <rect x={-w / 2} y={-30} width={w} height={h} rx={5} fill="#fffaf0" stroke={LINHA} strokeWidth={2} />
      <rect x={-w / 2} y={-30} width={5} height={h} rx={2} fill={cor} />
      <text x={2} y={-17} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={11} fill={LINHA}>{nome}</text>
      {arma ? <text x={2} y={-6} textAnchor="middle" fontFamily={SANS} fontSize={8.5} fill="#57534e">{arma}</text> : null}
    </g>
  );
};
