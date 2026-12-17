import React from "react";
import { LINHA, OURO, SANS } from "../Palco";
import { entre, fase, suave, type Pt } from "../cinema";
import { Cabeca, Heroi, type Atuacao, type Traje } from "../oficios/Heroi";
import { Anfora, Chamas, L, Papiro, Rocha, Rotulo, semente } from "../oficios/pecas";
import { Aguia } from "../prometeu/Lutadores";

// Quem mora no Tártaro. Origem no chão, no meio da cela; ~240 de altura. `v` é o volume do erro (1 a 4) e muda o bando;
// `a` (0..1) é a força da atuação: sobe quando um erro cai na cela.

export type P = { f: number; v: number; a: number };
const ciclo = (f: number, n: number) => (((f % n) + n) % n) / n;
const CALMO: Atuacao = { mao: { x: 92, y: -86 }, maoE: { x: -84, y: -84 }, testa: 0.5, boca: 0, inclina: 0, olhar: 0 };
const Gente: React.FC<{ f: number; tr: Traje; a?: Partial<Atuacao>; x?: number; y?: number; s?: number; vira?: number; giro?: number; naMao?: React.ReactNode }> = ({ f, tr, a = {}, x = 0, y = 0, s = 0.62, vira = 1, giro = 0, naMao }) => (
  <g transform={`translate(${x} ${y}) rotate(${giro}) scale(${s * vira} ${s})`}><Heroi f={f} tr={tr} a={{ ...CALMO, ...a }} naMao={naMao} /></g>
);
const CONDENADO: Traje = { manto: "#a16207", cabelo: "#57371c", barba: true, nu: true, pele: "#e0a982" };

/** Serpente: corpo que ondula de `de` até a cabeça em `ate`. */
const Cobra: React.FC<{ de: Pt; ate: Pt; f: number; cor: string; w?: number; k?: number; fogo?: number; curva?: number }> = ({ de, ate, f, cor, w = 16, k = 0, fogo = 0, curva = 40 }) => {
  const m = Math.sin(f / 13 + k) * curva, c1 = { x: entre(de.x, ate.x, 0.2) + m, y: entre(de.y, ate.y, 0.42) }, c2 = { x: entre(de.x, ate.x, 0.8) - m, y: entre(de.y, ate.y, 0.72) }, d = `M${de.x},${de.y} C${c1.x},${c1.y} ${c2.x},${c2.y} ${ate.x},${ate.y}`;
  const lado = ate.x >= de.x ? 1 : -1, boca = 4 + fogo * 9;
  return (
    <g strokeLinejoin="round" strokeLinecap="round">
      <path d={d} fill="none" stroke={LINHA} strokeWidth={w + 7} /><path d={d} fill="none" stroke={cor} strokeWidth={w} /><path d={d} fill="none" stroke="#000" strokeOpacity={0.22} strokeWidth={w * 0.5} strokeDasharray={`${w * 0.3} ${w * 0.8}`} />
      <g transform={`translate(${ate.x} ${ate.y}) scale(${(lado * w) / 16} ${w / 16}) rotate(${Math.sin(f / 11 + k) * 8})`} {...L} strokeWidth={3}>
        {fogo > 0.1 ? <g transform="translate(26 6) rotate(82)"><Chamas f={f} s={0.5 + fogo * 0.75} k={k} /></g> : null}
        <path d={`M-12,-2 Q0,${6 + boca} 24,${4 + boca} L22,${7 + boca} Q0,${15 + boca} -14,9 Z`} fill={cor} /><path d="M-15,-9 Q4,-24 28,-3 Q27,7 18,5 L-12,5 Z" fill={cor} /><polygon points="15,5 21,5 18,13" fill="#fff" strokeWidth={1.4} /><circle cx={7} cy={-7} r={4.6} fill="#fde047" strokeWidth={2} /><ellipse cx={8} cy={-7} rx={1.4} ry={3.4} fill={LINHA} stroke="none" /><path d="M0,-15 L14,-11" strokeWidth={3} />
      </g>
    </g>
  );
};
const Asa: React.FC<{ x: number; y: number; d: number; s: number; f: number; cor: string; forca?: number }> = ({ x, y, d, s, f, cor, forca = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${d * s} ${s}) rotate(${Math.sin(f / 5) * 13 * forca - 8})`} {...L}><path d="M0,0 C24,-60 70,-92 128,-96 C112,-74 112,-58 120,-38 C98,-46 88,-34 88,-12 C68,-26 56,-12 52,10 C38,-6 18,0 0,22 Z" fill={cor} /><path d="M4,2 C34,-40 70,-72 118,-92 M12,4 Q50,-30 92,-38 M12,8 Q34,-12 54,-10" fill="none" stroke="#000" strokeOpacity={0.35} strokeWidth={3} /></g>
);
const Placa: React.FC<{ x: number; y: number; t: string; cor?: string; tam?: number }> = ({ x, y, t, cor = "#b91c1c", tam = 15 }) => <Rotulo x={x} y={y} texto={t} cor={cor} tam={tam} claro />;
const Disco: React.FC<{ t?: string }> = ({ t = "SSD" }) => <g {...L} strokeWidth={3}><rect x={-25} y={-17} width={50} height={34} rx={5} fill="#94a3b8" /><rect x={-19} y={-11} width={38} height={22} rx={2} fill="#1e293b" strokeWidth={1.5} /><text y={5} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={13} stroke="none" fill="#7dd3fc">{t}</text></g>;
const Pente: React.FC = () => <g {...L} strokeWidth={2.6}><rect x={-32} y={-11} width={64} height={20} fill="#15803d" />{[-24, -9, 6].map((x) => <rect key={x} x={x} y={-7} width={12} height={10} fill="#0f172a" strokeWidth={1.4} />)}<path d="M-28,9 H28" stroke={OURO} strokeWidth={4} strokeDasharray="4 3" /></g>;
export const Alma: React.FC<{ x: number; y: number; f: number; k?: number; s?: number; cor?: string }> = ({ x, y, f, k = 0, s = 1, cor = "#c7d2fe" }) => (
  <g transform={`translate(${x} ${y + Math.sin(f / 10 + k) * 4}) scale(${s})`} {...L} strokeWidth={3}><path d={`M-18,0 V-28 Q-18,-50 0,-50 Q18,-50 18,-28 V0 l-6,${-6 + Math.sin(f / 6 + k) * 2} l-6,6 l-6,-6 l-6,6 l-6,-6 Z`} fill={cor} /><circle cx={-6} cy={-30} r={3.4} fill={LINHA} stroke="none" /><circle cx={7} cy={-30} r={3.4} fill={LINHA} stroke="none" /><ellipse cy={-19} rx={3.4} ry={5} fill={LINHA} stroke="none" /></g>
);

// ---------------------------------------------------------------- os grandes do fundo
const Cronos: React.FC<P> = ({ f, v, a }) => {
  const k = ciclo(f, 96 - a * 30), sobe = suave(fase(k, 0.12, 0.5)), comeu = k > 0.52, boca = comeu ? (k < 0.86 ? 0.25 + 0.5 * Math.abs(Math.sin(k * 60)) : 0.1) : 0.2 + sobe * 2.1;
  return (
    <g>
      {Array.from({ length: 2 + v * 2 }, (_, j) => <g key={j} transform={`translate(${-196 + (j % 3) * 52 + (j > 2 ? 14 : 0) + (j > 5 ? 10 : 0)} ${-18 - Math.floor(j / 3) * 33}) rotate(${semente(j) * 16 - 8})`}><Disco /></g>)}
      <g transform="translate(160 4) rotate(4)" {...L}><path d="M-5,0 L-5,-150 H5 V0 Z" fill="#7a4a20" /><path d="M0,-150 C-10,-222 -92,-226 -112,-168 C-84,-200 -40,-194 -22,-146 Z" fill="#cbd5e1" /></g>
      <clipPath id="tar-cro"><rect x={-240} y={-420} width={480} height={420} /></clipPath>
      <g clipPath="url(#tar-cro)"><Gente f={f} s={1.28} y={84} tr={{ manto: "#7f1d1d", cabelo: "#a8a29e", barba: true, nu: true, pele: "#c77f5e", cabeca: "diadema" }} a={{ testa: -1, boca, mao: { x: entre(104, 34, sobe * (comeu ? 1 - fase(k, 0.56, 0.8) : 1)), y: entre(-70, -184, sobe * (comeu ? 1 - fase(k, 0.56, 0.8) : 1)) }, maoE: { x: -96, y: -92 + Math.sin(f / 9) * 5 }, inclina: Math.sin(f / 24) * 2 }} naMao={comeu ? null : <Disco />} />
        <circle cx={4} cy={-66} r={26 + Math.sin(f / 6) * 4 + (comeu ? 12 * (1 - fase(k, 0.52, 1)) : 0)} fill="#38bdf8" opacity={0.28 + a * 0.2} /></g>
      <path d="M-120,2 l18,-20 l26,14 l30,-18 l32,16 l28,-18 l34,18 l26,-14 l20,22 Z" fill="#3b1a1f" {...L} />
    </g>
  );
};
const Tifao: React.FC<P> = ({ f, v, a }) => {
  const g = Math.sin(f / 18) * 3, n = 2 + v, corpo = "#3f7d58", abre = 0.35 + a * 0.65;
  return (
    <g>
      {[-1, 1].map((d) => <Asa key={d} x={d * 44} y={-150 + g} d={d} s={1.3} f={f * 0.5} cor="#5b2333" />)}
      {[-1, 1].map((d) => <Cobra key={d} de={{ x: d * 20, y: -40 }} ate={{ x: d * (166 + Math.sin(f / 15) * 8), y: -44 - a * 20 }} f={f} k={d} w={34} cor="#4d8f55" curva={26} />)}
      {Array.from({ length: n }, (_, j) => { const d = j % 2 ? 1 : -1, r = Math.floor(j / 2); return <Cobra key={"o" + j} de={{ x: d * 44, y: -152 + g }} ate={{ x: d * (78 + r * 38), y: -236 + r * 34 + Math.sin(f / 10 + j) * 8 }} f={f} k={j * 1.9} w={15} cor={j % 3 ? "#65a30d" : "#84cc16"} fogo={a * (Math.sin(f / 8 + j) > 0 ? 1 : 0.3)} curva={20} />; })}
      <g {...L} strokeWidth={4}>
        <path d={`M-62,-30 C-84,-110 -70,${-176 + g} 0,${-176 + g} C70,${-176 + g} 84,-110 62,-30 Q0,-4 -62,-30 Z`} fill={corpo} /><path d="M-34,-132 q17,16 33,0 q17,16 35,0 M0,-126 V-58 M-20,-98 h40 M-18,-76 h36" fill="none" stroke="#000" strokeOpacity={0.3} strokeWidth={5} strokeLinecap="round" />
        <path d={`M-58,-34 q14,20 28,4 q14,18 30,3 q16,17 30,-2 q14,14 28,-6 V-52 H-58 Z`} fill="#4d8f55" />
        {[-1, 1].map((d) => { const m = { x: d * 96, y: -86 - a * 22 + Math.sin(f / 5) * 4 * a }; return <g key={d}><path d={`M${d * 58},-140 Q${d * 112},-132 ${m.x},${m.y}`} fill="none" stroke={LINHA} strokeWidth={33} strokeLinecap="round" /><path d={`M${d * 58},-140 Q${d * 112},-132 ${m.x},${m.y}`} fill="none" stroke={corpo} strokeWidth={24} strokeLinecap="round" /><g transform={`translate(${m.x} ${m.y + 4}) rotate(${d * 24 + Math.sin(f / 4) * 5 * a})`}><Pente /></g><circle cx={m.x} cy={m.y} r={16} fill={corpo} /></g>; })}
        <g transform={`translate(0 ${-196 + g}) rotate(${Math.sin(f / 21) * 5})`}>
          {[-1, 1].map((d) => <path key={d} d={`M${d * 22},-26 C${d * 34},-52 ${d * 60},-50 ${d * 56},-78 C${d * 78},-52 ${d * 58},-18 ${d * 32},-8 Z`} fill="#e7d3a1" />)}
          <path d="M-40,-4 C-44,-50 44,-50 40,-4 C40,30 24,44 0,44 C-24,44 -40,30 -40,-4 Z" fill={corpo} /><path d="M-40,2 C-30,52 30,52 40,2 L30,48 L16,38 L4,60 L-10,40 L-26,50 Z" fill="#1f3b2a" />
          <ellipse cy={22} rx={21} ry={5 + abre * 13} fill="#450a0a" /><path d={`M-17,${18 - abre * 7} l5,9 l6,-10 l6,11 l6,-11 l6,10 l5,-9`} fill="#fff" strokeWidth={1.6} />
          {a > 0.2 ? <g transform="translate(0 24) rotate(180)"><Chamas f={f} s={0.55 * a} /></g> : null}
          {[-1, 1].map((d) => <g key={d}><ellipse cx={d * 17} cy={-10} rx={10} ry={7.5} fill="#fb923c" strokeWidth={2.6} /><circle cx={d * 16} cy={-9} r={3.4} fill="#7f1d1d" stroke="none" /><path d={`M${d * 5},-13 L${d * 31},-25`} strokeWidth={6} strokeLinecap="round" /></g>)}
        </g>
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- os condenados
const Sisifo: React.FC<P> = ({ f, v, a }) => {
  const k = ciclo(f, 170), sobe = k < 0.66, q = sobe ? 0.3 + 0.54 * (k / 0.66) + Math.sin(f / 5) * 0.012 : 0.3 + 0.54 * (1 - Math.pow(fase(k, 0.72, 0.97), 2)), r = 34 + v * 4, ang = -24;
  const no = (u: number): Pt => ({ x: -142 + u * 270, y: -u * 120 }), p = no(q), h = no(Math.max(-0.09, (sobe ? q : Math.min(q, 0.66)) - 0.37)), tarde = k > 0.6 && k < 0.82;
  return (
    <g>
      <path d="M-166,4 L-150,0 L132,-125 L150,-118 L166,4 Z" fill="#5b3a3a" {...L} /><path d="M-96,-12 l22,-4 M-20,-26 l30,-8 M50,-40 l26,-6 M96,-84 l18,-4" stroke="#8b5e55" strokeWidth={5} strokeLinecap="round" />
      <path d="M134,-124 V-176 M134,-176 l34,9 l-34,10" fill="#22c55e" {...L} />
      <Gente f={f} x={h.x} y={h.y + 2} s={0.6} giro={sobe ? 3 : -5} tr={{ ...CONDENADO, manto: "#92400e" }} a={sobe ? { mao: { x: 122, y: -150 }, maoE: { x: 62, y: -112 }, testa: -0.8, boca: 0.2 + 0.2 * Math.sin(f / 7), inclina: 5, olhar: 1 } : { mao: { x: 92, y: -226 }, maoE: { x: -88, y: -226 }, testa: 1, boca: 1, olhar: 1 }} />
      <g transform={`translate(${p.x + Math.sin((ang * Math.PI) / 180) * r} ${p.y - Math.cos((ang * Math.PI) / 180) * r})`}>
        <g transform={`rotate(${q * 420})`}><Rocha p={{ x: 0, y: 0 }} s={r / 39} cor="#9a8f95" /></g>
        <circle r={r * 0.6} fill="#fffaf0" stroke={LINHA} strokeWidth={4} />{[0, 90, 180, 270].map((g) => <line key={g} x1={0} y1={-r * 0.5} x2={0} y2={-r * 0.4} transform={`rotate(${g})`} stroke={LINHA} strokeWidth={3} />)}
        <path d={`M0,0 L0,${-r * 0.42}`} transform={`rotate(${(k / 0.66) * 360})`} stroke="#b91c1c" strokeWidth={4.5} strokeLinecap="round" /><path d={`M0,0 L0,${-r * 0.28}`} transform={`rotate(${(k / 0.66) * 90})`} stroke={LINHA} strokeWidth={5} strokeLinecap="round" />
      </g>
      {tarde ? <Placa x={62} y={-222} t="tempo esgotado" tam={16 + a * 2} /> : null}
    </g>
  );
};
const Ixion: React.FC<P> = ({ f, v, a }) => {
  const g = f * (1.6 + v * 0.35 + a * 2), R = 100;
  return (
    <g transform="translate(0 -122)">
      <path d="M-14,0 L-52,124 H-30 L0,20 L30,124 H52 L14,0 Z" fill="#57402f" {...L} />
      <g transform={`rotate(${g})`}>
        {Array.from({ length: 12 }, (_, j) => <g key={j} transform={`rotate(${j * 30}) translate(0 ${-R - 2}) rotate(-24)`}><Chamas f={f} s={0.42 + a * 0.16} k={j} /></g>)}
        <circle r={R} fill="none" stroke={LINHA} strokeWidth={23} /><circle r={R} fill="none" stroke="#a0622d" strokeWidth={15} /><circle r={R} fill="none" stroke="#5b3417" strokeWidth={3} strokeDasharray="4 22" />
        {[0, 45, 90, 135].map((d) => <g key={d} transform={`rotate(${d})`}><rect x={-R + 6} y={-5} width={2 * R - 12} height={10} fill="#a0622d" {...L} strokeWidth={2.6} /></g>)}
        <Gente f={f} y={78} s={0.62} tr={CONDENADO} a={{ mao: { x: 108, y: -226 }, maoE: { x: -104, y: -226 }, testa: 1, boca: 0.9, olhar: Math.sin(f / 5) }} />
        {[[-58, -62], [60, -62]].map(([x, y]) => <circle key={x} cx={x} cy={y} r={10} fill="none" stroke="#e2e8f0" strokeWidth={5} />)}
      </g>
      {[0, 1, 2].map((j) => { const q = ciclo(f + j * 30, 90); return <text key={j} x={96 + q * 12} y={-62 - q * 76} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={17} fill="#fde68a" stroke={LINHA} strokeWidth={4} paintOrder="stroke" opacity={Math.sin(q * Math.PI)}>de novo</text>; })}
    </g>
  );
};
const Tantalo: React.FC<P> = ({ f, v, a }) => {
  const k = 0.5 - 0.5 * Math.cos((f / 120) * Math.PI * 2), foge = suave(fase(k, 0.45, 0.95)), agua = -62 + foge * 26;
  return (
    <g>
      <path d="M156,4 C130,-60 168,-130 130,-226 L112,-222 C136,-140 96,-70 108,4 Z" fill="#5b3a24" {...L} />
      <g transform={`translate(0 ${-foge * 30}) rotate(${-foge * 5} 130 -224)`}>
        <path d="M134,-214 Q60,-262 -50,-232" fill="none" stroke={LINHA} strokeWidth={14} strokeLinecap="round" /><path d="M134,-214 Q60,-262 -50,-232" fill="none" stroke="#5b3a24" strokeWidth={8} strokeLinecap="round" />
        {Array.from({ length: 7 }, (_, j) => <ellipse key={j} cx={112 - j * 25} cy={-232 - Math.sin(j) * 8} rx={15} ry={8} fill={j % 2 ? "#3f7d3a" : "#5da04e"} {...L} strokeWidth={2.4} transform={`rotate(${j * 37} ${112 - j * 25} ${-232})`} />)}
        {Array.from({ length: 1 + v }, (_, j) => <g key={j} transform={`translate(${-34 + j * 36} ${-206 + Math.sin(f / 9 + j) * 3})`} {...L} strokeWidth={3}><path d="M0,-22 V-14" /><circle r={16} fill="#fb7185" /><path d="M0,-8 V6 M-6,1 L0,8 L6,1" stroke="#fff" strokeWidth={4} fill="none" strokeLinecap="round" /></g>)}
      </g>
      <Gente f={f} x={-58} y={26} s={0.78} tr={{ ...CONDENADO, manto: "#4d7c0f" }} a={{ mao: { x: entre(74, 92, k), y: entre(-150, -252, k) }, maoE: { x: -70, y: -90 }, testa: 1, boca: 0.4 + a * 0.5, olhar: 1, inclina: k * 6 }} />
      <path d={`M-166,6 V${agua} ${Array.from({ length: 9 }, (_, j) => `Q${-157 + j * 37},${agua - 6 * Math.sin(f / 9 + j)} ${-138 + j * 37},${agua}`).join(" ")} V6 Z`} fill="#0ea5e9" fillOpacity={0.72} {...L} /><path d={`M-120,${agua + 18} h40 M10,${agua + 26} h52 M90,${agua + 14} h24`} stroke="#bae6fd" strokeWidth={4} strokeLinecap="round" />
    </g>
  );
};
const Piritoo: React.FC<P> = ({ f, v, a }) => (
  <g>{(v >= 3 ? [-74, 78] : [0]).map((x, j) => (
    <g key={x} transform={`translate(${x} 0) scale(${v >= 3 ? 0.86 : 1.06})`}>
      <path d="M-58,0 V-176 Q0,-222 58,-176 V0 Z" fill="#78716c" {...L} /><path d="M-42,-60 V-162 Q0,-192 42,-162 V-60 Z" fill="#57534e" {...L} strokeWidth={2.6} />
      <clipPath id={`tar-pir${j}`}><rect x={-120} y={-260} width={240} height={188} /></clipPath><g clipPath={`url(#tar-pir${j})`}><Gente f={f + j * 37} y={30} s={0.82} tr={{ ...CONDENADO, manto: j ? "#0f766e" : "#7c3aed", cabelo: j ? "#1c1917" : "#78350f" }} a={{ mao: { x: 82, y: -112 + Math.sin(f / 3) * 5 * a }, maoE: { x: -80, y: -112 - Math.sin(f / 3) * 5 * a }, testa: 1, boca: 0.2 + a * 0.6, olhar: Math.sin(f / 22 + j), inclina: Math.sin(f / 4) * 4 * a }} /></g>
      <path d="M-44,-76 H44 V-44 H40 V-4 H12 V-40 H-12 V-4 H-40 V-44 H-44 Z" fill={j ? "#0f766e" : "#7c3aed"} {...L} /><rect x={-70} y={-94} width={26} height={94} fill="#8b8680" {...L} /><rect x={44} y={-94} width={26} height={94} fill="#8b8680" {...L} />
      <Cobra de={{ x: -66, y: -22 }} ate={{ x: 52, y: -128 + Math.sin(f / 9) * 4 }} f={f} k={j} w={13} cor="#65a30d" curva={16} /><Cobra de={{ x: 64, y: -10 }} ate={{ x: -50, y: -92 }} f={f} k={j + 2} w={12} cor="#4d7c0f" curva={14} />
    </g>))}<Placa x={0} y={-226} t="pedido errado" /></g>
);
const Ticio: React.FC<P> = ({ f, v, a }) => {
  const k = ciclo(f, 130), bica = k < 0.5 ? Math.max(0, Math.sin(f / 4)) : 0, cura = fase(k, 0.55, 0.95);
  return (
    <g>
      <path d="M-164,4 L-150,-44 L-60,-60 L60,-56 L150,-40 L164,4 Z" fill="#5f5057" {...L} />
      <g transform="translate(110 -62)"><Gente f={f} giro={-90} s={0.94} tr={{ ...CONDENADO, pele: "#d89a74", manto: "#7c2d12" }} a={{ mao: { x: 92, y: -206 + bica * 10 }, maoE: { x: -70, y: -210 }, testa: 1, boca: bica > 0.3 ? 1 : 0.25, olhar: 0 }} /></g>
      <circle cx={2} cy={-82} r={11 + cura * 9 + Math.sin(f / 4) * 1.5} fill={cura > 0 ? "#4ade80" : "#dc2626"} opacity={0.85} {...L} strokeWidth={2.6} />
      {cura > 0 && cura < 1 ? Array.from({ length: 6 }, (_, j) => <circle key={j} cx={2 + Math.cos(j * 1.05 + f / 9) * (34 - cura * 14)} cy={-82 + Math.sin(j * 1.05 + f / 9) * (34 - cura * 14)} r={4} fill="#bbf7d0" />) : null}
      {Array.from({ length: Math.min(3, v) }, (_, j) => <g key={j} transform={`translate(${[34, -44, 96][j]} ${[-98, -112, -150][j] + Math.sin(f / 8 + j) * (j === 2 ? 8 : 1)}) scale(${j ? 0.95 : 1.15})`}><Aguia f={f + j * 31} susto={j === 2 ? 0.9 : cura > 0 ? 0.5 : a * 0.3} bica={j === 0 ? bica : bica * 0.5} /></g>)}
      <g {...L}><path d="M-150,-40 l-6,-30 M140,-38 l10,-28" stroke="#cbd5e1" strokeWidth={7} strokeDasharray="8 5" /></g>
      <Placa x={-70} y={-212} t={cura > 0 ? "recomeçou" : "interrompida"} cor={cura > 0 ? "#15803d" : "#b91c1c"} />
    </g>
  );
};
const Danaides: React.FC<P> = ({ f, v, a }) => {
  const pos: [number, number][] = [[-112, 1], [112, -1], [-74, 1], [76, -1]], CORES = ["#0e7490", "#be185d", "#7e22ce", "#b45309"];
  return (
    <g>
      {pos.slice(0, v).map((_, q) => q).reverse().map((j) => {
        const [x, d] = pos[j], k = 0.5 + 0.5 * Math.sin(f / 15 + j * 1.7), atras = j > 1;
        return <g key={j}><Gente f={f + j * 19} x={x} y={atras ? -44 : 0} s={atras ? 0.6 : 0.66} vira={d} tr={{ manto: CORES[j], cabelo: ["#1d1d2b", "#7c2d12", "#a16207", "#3b2412"][j], estilo: "longo", cabeca: j % 2 ? "louro" : "diadema" }} a={{ mao: { x: 88, y: -206 - k * 8 }, maoE: { x: 40, y: -120 }, testa: 0.8, boca: a * 0.4, olhar: 1 }}
          naMao={<g transform={`rotate(${70 + k * 34}) scale(0.36)`}><Anfora x={0} y={40} nivel={0.6} cor="#38bdf8" f={f} id={`tar-j${j}`} /></g>} /></g>;
      })}
      {pos.slice(0, v).map(([x, d], j) => <path key={j} d={`M${x + d * (j > 1 ? 66 : 76)},${j > 1 ? -152 : -140} Q${x * 0.18},${-176} ${x * 0.08},-128`} fill="none" stroke="#7dd3fc" strokeWidth={8} strokeLinecap="round" strokeDasharray="14 7" strokeDashoffset={-f * 3} />)}
      <Anfora x={0} y={0} s={0.86} nivel={1} cor="#0ea5e9" f={f} id="tar-jarro" treme={a * 0.7} />
      {[[-34, -40], [30, -62], [10, -24]].map(([x, y], j) => { const q = ciclo(f + j * 9, 26); return <g key={j}><circle cx={x} cy={y} r={5} fill={LINHA} /><circle cx={x + Math.sign(x) * q * 26} cy={y + q * q * -y} r={5 * (1 - q * 0.4)} fill="#38bdf8" {...L} strokeWidth={1.6} /></g>; })}
      <ellipse cx={0} cy={2} rx={110 + Math.sin(f / 10) * 5} ry={9} fill="#38bdf8" opacity={0.7} />
    </g>
  );
};

// ---------------------------------------------------------------- monstros, guardiões e deuses
const Quimera: React.FC<P> = ({ f, v, a }) => {
  const r = Math.sin(f / 14) * 2.5, pelo = "#d98e2b", s = 0.9 + v * 0.06, fogo = 0.35 + a * 0.65;
  return (
    <g transform={`scale(${s})`} {...L} strokeWidth={4}>
      <Cobra de={{ x: 96, y: -86 }} ate={{ x: 112 + Math.sin(f / 12) * 10, y: -196 }} f={f} w={17} cor="#65a30d" curva={34} fogo={a * 0.4} />
      {[[-46, 0], [78, 3]].map(([x, q]) => <path key={x} d={`M${x - 13},-64 L${x - 15 + Math.sin(f / 9 + q) * 3},0 H${x + 15} L${x + 15},-64 Z`} fill="#b06f1c" />)}
      <path d={`M-70,-70 C-78,${-122 + r} 20,${-128 + r} 74,-112 C118,-100 116,-52 88,-44 C40,-30 -56,-30 -70,-70 Z`} fill={pelo} />
      {[[-66, 1], [56, 2]].map(([x, q]) => <path key={x} d={`M${x - 14},-58 L${x - 17 + Math.sin(f / 9 + q) * 3},0 H${x + 15} L${x + 15},-58 Z`} fill={pelo} />)}
      <g transform={`translate(34 ${-118 + r}) rotate(${Math.sin(f / 17) * 7})`}><path d="M-15,8 L-10,-40 H14 L20,8 Z" fill="#e7e5e4" /><path d="M-14,-66 C-34,-88 -30,-104 -8,-100 C-18,-90 -10,-78 0,-70 M10,-68 C8,-96 24,-108 42,-96 C26,-92 24,-80 20,-68" fill="#78716c" /><path d="M-38,-38 C-38,-56 -18,-72 6,-70 C24,-68 26,-42 14,-34 C0,-26 -34,-26 -38,-38 Z" fill="#f5f5f4" /><path d="M-30,-28 q-2,18 6,24 q4,-12 8,-24" fill="#d6d3d1" strokeWidth={3} /><ellipse cx={-8} cy={-52} rx={6} ry={5} fill="#fde047" strokeWidth={2.4} /><path d="M-11,-52 h6" strokeWidth={3} /></g>
      <g transform={`translate(-84 ${-104 + r}) rotate(${-Math.sin(f / 12) * 4})`}>
        {Array.from({ length: 14 }, (_, j) => { const g = (j / 14) * 6.283; return <path key={j} d={`M${Math.cos(g - 0.28) * 38},${Math.sin(g - 0.28) * 38} L${Math.cos(g) * (62 + Math.sin(f / 7 + j) * 3)},${Math.sin(g) * 62} L${Math.cos(g + 0.28) * 38},${Math.sin(g + 0.28) * 38} Z`} fill={j % 2 ? "#92400e" : "#b45309"} strokeWidth={3} />; })}
        <circle r={40} fill={pelo} /><ellipse cx={-16} cy={14} rx={25} ry={17} fill="#f3c77c" /><path d="M-40,6 q8,-9 15,0 z" fill={LINHA} /><ellipse cx={-18} cy={25} rx={14} ry={4 + fogo * 9} fill="#450a0a" /><polygon points="-29,18 -23,18 -26,27" fill="#fff" strokeWidth={1.4} /><polygon points="-13,18 -7,18 -10,27" fill="#fff" strokeWidth={1.4} />
        {[-24, 8].map((x) => <g key={x}><ellipse cx={x} cy={-9} rx={7} ry={6} fill="#fde047" strokeWidth={2.4} /><circle cx={x - 2} cy={-9} r={2.8} fill={LINHA} stroke="none" /></g>)}<path d="M-35,-20 L-17,-14 M0,-14 L18,-22" strokeWidth={5} strokeLinecap="round" />
        <g transform="translate(-30 30) rotate(-104)"><Chamas f={f} s={0.5 + fogo * 0.6} /></g>
      </g>
      {["{", "?", "]", "}"].map((c, j) => { const q = ciclo(f + j * 21, 84); return <text key={c} x={-122 - q * 44} y={-76 + Math.sin(q * 5 + j) * 22 - q * 20} textAnchor="middle" fontFamily="ui-monospace, monospace" fontWeight={900} fontSize={30} fill="#fff7ed" stroke={LINHA} strokeWidth={5} paintOrder="stroke" opacity={Math.sin(q * Math.PI)} transform={`rotate(${q * 40 - 20} ${-122 - q * 44} -76)`}>{c}</text>; })}
    </g>
  );
};
const Hidra: React.FC<P> = ({ f, v, a }) => {
  const n = 3 + v, k = ciclo(f, 180), cai = fase(k, 0.3, 0.4), nasce = suave(fase(k, 0.5, 0.75)) * (1 - fase(k, 0.94, 1)), meio = Math.floor(n / 2);
  const topo = (j: number): Pt => { const u = n === 1 ? 0 : (j / (n - 1)) * 2 - 1; return { x: u * 124, y: -222 + u * u * 74 + Math.sin(f / 12 + j) * 7 }; };
  return (
    <g>
      <Cobra de={{ x: 40, y: -22 }} ate={{ x: 158, y: -30 }} f={f} w={22} cor="#0f766e" curva={10} />
      {Array.from({ length: n }, (_, j) => {
        const t = topo(j);
        if (j !== meio) return <Cobra key={j} de={{ x: (j - meio) * 13, y: -50 }} ate={t} f={f} k={j * 1.3} w={18} cor={j % 2 ? "#14b8a6" : "#0d9488"} fogo={a * 0.5} curva={24} />;
        const toco = { x: 0, y: -118 };
        return <g key={j}>{cai < 1 && k < 0.5 ? <Cobra de={{ x: 0, y: -50 }} ate={{ x: t.x + cai * 70, y: t.y + cai * cai * 190 }} f={f} w={18} cor="#14b8a6" /> : null}{k >= 0.4 ? <g><path d={`M0,-50 L${toco.x},${toco.y}`} stroke={LINHA} strokeWidth={26} /><path d={`M0,-50 L${toco.x},${toco.y}`} stroke="#14b8a6" strokeWidth={18} /><ellipse cx={0} cy={-119} rx={11} ry={5} fill="#b91c1c" {...L} strokeWidth={2.6} />{nasce > 0.02 ? [-1, 1].map((d) => <Cobra key={d} de={toco} ate={{ x: d * 34 * nasce, y: -118 - 112 * nasce }} f={f} k={d} w={8 + nasce * 8} cor="#2dd4bf" curva={12} />) : null}</g> : null}</g>;
      })}
      <path d="M-86,4 C-98,-60 -46,-84 0,-84 C46,-84 98,-60 86,4 Z" fill="#0d9488" {...L} strokeWidth={4} /><path d="M-40,-2 C-46,-44 46,-44 40,-2 Z" fill="#99f6e4" {...L} strokeWidth={2.6} /><path d="M-32,-14 h64 M-28,-25 h56" stroke="#0d9488" strokeWidth={4} />{[-72, 72].map((x) => <path key={x} d={`M${x - 20},4 q2,-20 20,-20 q18,0 20,20 Z`} fill="#0f766e" {...L} />)}
    </g>
  );
};
const CoroaCobra: React.FC<{ f: number; n?: number }> = ({ f, n = 7 }) => <g>{Array.from({ length: n }, (_, j) => { const g = Math.PI * (1.08 + (j / (n - 1)) * 0.84), r = 60 + (j % 2) * 8; return <Cobra key={j} de={{ x: Math.cos(g) * 24, y: -4 + Math.sin(g) * 20 }} ate={{ x: Math.cos(g) * r, y: -4 + Math.sin(g) * r }} f={f * 1.4} k={j * 1.4} w={7.5} cor={j % 2 ? "#4d7c0f" : "#84cc16"} curva={9} />; })}</g>;
const FURIAS = [["#7f1d1d", "#1c1917"], ["#4c1d95", "#292524"], ["#134e4a", "#0c0a09"]];
/** Uma Fúria voando: asas de morcego, cabelo de cobra, açoite. Centro do corpo em 0,0. */
export const Furia: React.FC<{ f: number; qual: number; s?: number; vira?: number; bate?: number }> = ({ f, qual, s = 1, vira = 1, bate = 0 }) => {
  const [manto, cab] = FURIAS[qual % 3], o = Math.sin(f / 8 + qual) * 6, w = Math.sin(f / 9 + qual * 2), chic = bate > 0 ? Math.sin(bate * Math.PI) : 0.2 + 0.2 * w;
  return (
    <g transform={`scale(${s * vira} ${s})`}>
      {[-1, 1].map((d) => <Asa key={d} x={d * 12} y={-10} d={d} s={0.82} f={f * 1.7 + qual * 5} cor="#57233a" forca={1.8} />)}
      <path d={`M-22,-20 Q0,-30 24,-20 C34,14 26,40 ${18 + o},74 L${6 + o},58 L${-4 + o},82 L${-12 + o},58 L${-26 + o},70 C-30,40 -34,10 -22,-20 Z`} fill={manto} {...L} strokeWidth={4} /><path d={`M-10,-14 Q-4,20 ${-6 + o},50 M8,-14 Q12,20 ${8 + o},44`} fill="none" stroke="#000" strokeOpacity={0.35} strokeWidth={4} strokeLinecap="round" />
      <path d="M-20,-14 L-44,14" stroke={LINHA} strokeWidth={17} strokeLinecap="round" /><path d="M-20,-14 L-44,14" stroke="#b6c7a6" strokeWidth={10} strokeLinecap="round" />
      <path d={`M22,-14 L${50},${-20 - chic * 30}`} stroke={LINHA} strokeWidth={17} strokeLinecap="round" /><path d={`M22,-14 L${50},${-20 - chic * 30}`} stroke="#b6c7a6" strokeWidth={10} strokeLinecap="round" />
      <path d={`M50,${-20 - chic * 30} C${90},${-70 - chic * 40} ${104 + chic * 34},${-10 + chic * 20} ${92 + chic * 46},${30 + chic * 34}`} fill="none" stroke={LINHA} strokeWidth={8} strokeLinecap="round" /><path d={`M50,${-20 - chic * 30} C${90},${-70 - chic * 40} ${104 + chic * 34},${-10 + chic * 20} ${92 + chic * 46},${30 + chic * 34}`} fill="none" stroke="#f97316" strokeWidth={3.6} strokeLinecap="round" />
      <g transform={`translate(2 -54) rotate(${w * 5})`}><CoroaCobra f={f + qual * 11} /><Cabeca f={f + qual * 40} tr={{ manto, cabelo: cab, estilo: "longo", pele: "#b6c7a6" }} a={{ testa: -1, boca: 0.35 + chic * 0.6, olhar: 0.8 }} /></g>
    </g>
  );
};
const Furias: React.FC<P> = ({ f, v, a }) => {
  const n = Math.min(3, v), corre = Math.sin(f / 30) * 70, k = ciclo(f, 50 - a * 16), vai = Math.cos(f / 30) > 0 ? 1 : -1;
  return (
    <g>
      <g transform={`translate(${corre} ${-30 - Math.abs(Math.sin(f / 4)) * 10}) scale(${vai} 1)`}><Papiro s={1.05} texto="teste" giro={Math.sin(f / 4) * 8} /><path d={`M-10,20 l${-6 + Math.sin(f / 3) * 9},14 M12,20 l${4 - Math.sin(f / 3) * 9},14`} stroke={LINHA} strokeWidth={6} strokeLinecap="round" /><circle cx={-8} cy={-12} r={3.4} fill={LINHA} /><circle cx={8} cy={-12} r={3.4} fill={LINHA} /></g>
      {Array.from({ length: n }, (_, j) => { const d = [-1, 1, 0][j], q = Math.sin(f / 21 + j * 2.1); return <g key={j} transform={`translate(${n === 1 ? corre - 60 : d * 98 + q * 12} ${j === 2 ? -186 + q * 8 : -112 + q * 14})`}><Furia f={f} qual={j} s={j === 2 ? 0.72 : 0.84} vira={j === 1 ? -1 : 1} bate={j === Math.floor(f / 50) % n ? k : 0} /></g>; })}
    </g>
  );
};
const Campe: React.FC<P> = ({ f, v, a }) => (
  <g>
    <g {...L}>{[-140, -112, 112, 140].map((x) => <path key={x} d={`M${x},0 V-214`} stroke="#475569" strokeWidth={10} />)}<path d="M-158,-196 H158 M-158,-30 H158" stroke="#475569" strokeWidth={9} /></g>
    {[-1, 1].map((d) => <Asa key={d} x={d * 22} y={-146} d={d} s={0.94} f={f * 0.6} cor="#5b2333" />)}
    <g {...L}><path d={`M30,-34 C150,-20 150,-120 ${112},${-188 - a * 16}`} fill="none" stroke={LINHA} strokeWidth={30} strokeLinecap="round" /><path d={`M30,-34 C150,-20 150,-120 112,${-188 - a * 16}`} fill="none" stroke="#9f5f2f" strokeWidth={21} strokeLinecap="round" strokeDasharray="15 5" /><path d={`M112,${-188 - a * 16} q-34,-30 -48,10 q22,-12 42,10 Z`} fill="#dc2626" /></g>
    <path d="M-40,-92 C-96,-60 -90,4 -20,4 H60 C110,4 100,-50 46,-46 C40,-60 44,-80 40,-92 Z" fill="#4d7c0f" {...L} strokeWidth={4} /><path d="M-60,-30 h44 M-52,-14 h70" stroke="#a3e635" strokeWidth={5} strokeLinecap="round" />
    <clipPath id="tar-cam"><rect x={-140} y={-300} width={280} height={216} /></clipPath><g clipPath="url(#tar-cam)"><Gente f={f} s={0.88} y={-6} tr={{ manto: "#166534", cabelo: "#14532d", estilo: "longo", pele: "#c9b28a" }} a={{ testa: -1, boca: 0.2 + a * 0.8, mao: { x: 96, y: -150 }, maoE: { x: -92, y: -180 }, olhar: Math.sin(f / 26) }} naMao={<g transform={`rotate(${Math.sin(f / 10) * 12})`} {...L}><circle cy={20} r={17} fill="none" stroke={OURO} strokeWidth={6} />{Array.from({ length: 1 + v }, (_, j) => <path key={j} d="M0,34 v28 m0,-5 h9 m-9,-9 h7" stroke={OURO} strokeWidth={6} transform={`rotate(${(j - v / 2) * 26} 0 20)`} fill="none" />)}</g>} /></g>
    <Placa x={-78} y={-222} t="acesso negado" tam={13} />
  </g>
);
const Aloadas: React.FC<P> = ({ f, v, a }) => {
  const k = ciclo(f, 140), ergue = suave(fase(k, 0, 0.5)), cai = fase(k, 0.72, 0.95), n = 1 + Math.min(3, v);
  return (
    <g>
      {Array.from({ length: n }, (_, j) => <path key={j} transform={`translate(${Math.sin(f / 5) * a * 2 * j} ${-j * 42})`} d={`M${-62 + j * 9},0 L${-22 + j * 4},-52 L-6,-40 L12,-58 L${62 - j * 9},0 Z`} fill={["#57534e", "#6b5d57", "#7b6a62", "#8a786f"][j]} {...L} />)}
      <g transform={`translate(${cai * 90} ${entre(-60, -n * 42 - 46, ergue) + cai * cai * 170}) rotate(${cai * 160})`}><Rocha p={{ x: 0, y: 0 }} s={0.72} cor="#a8938a" /></g>
      {[-1, 1].map((d) => <Gente key={d} f={f + d * 20} x={d * 104} s={0.74} vira={-d} tr={{ manto: d < 0 ? "#9a3412" : "#1e40af", cabelo: "#78350f", barba: true, nu: true, pele: "#d19a78" }} a={{ mao: { x: entre(70, 96, ergue), y: entre(-120, -240, ergue) }, maoE: { x: entre(50, 60, ergue), y: entre(-110, -236, ergue) }, testa: -0.6, boca: cai > 0 ? 1 : 0.2, olhar: 1 }} />)}
      <g transform={`translate(0 ${-262 + Math.sin(f / 12) * 3})`}><polygon points="0,-18 5,-6 18,-5 8,3 12,16 0,9 -12,16 -8,3 -18,-5 -5,-6" fill={OURO} {...L} strokeWidth={2.6} /></g>
    </g>
  );
};
const Caronte: React.FC<P> = ({ f, v, a }) => {
  const b = Math.sin(f / 15) * 4, onda = (y: number, k: number) => `M-166,6 V${y} ${Array.from({ length: 9 }, (_, j) => `Q${-157 + j * 37},${y - 9 * Math.sin(f / 8 + j + k)} ${-138 + j * 37},${y}`).join(" ")} V6 Z`;
  return (
    <g>
      <path d="M96,4 V-58 L166,-66 V4 Z" fill="#57402f" {...L} />{Array.from({ length: 1 + Math.min(2, v) }, (_, j) => <Alma key={j} x={118 + j * 22} y={-62 - (j % 2) * 4} f={f} k={j} s={0.82} />)}
      <path d={onda(-34, 2)} fill="#155e75" {...L} />
      <g transform={`translate(-32 ${-26 + b}) rotate(${Math.sin(f / 19) * 3 + a * Math.sin(f / 3) * 3})`}>
        <path d={`M62,-196 L${84},40`} stroke={LINHA} strokeWidth={12} strokeLinecap="round" /><path d="M62,-196 L84,40" stroke="#a16207" strokeWidth={6} strokeLinecap="round" />
        <path d="M-38,-18 C-48,-90 -34,-130 0,-142 C34,-130 46,-90 36,-18 Z" fill="#292b45" {...L} strokeWidth={4} /><path d="M-18,-24 Q-22,-76 -8,-104 M12,-24 Q18,-70 10,-100" fill="none" stroke="#000" strokeOpacity={0.4} strokeWidth={4} />
        <path d="M22,-108 L66,-112" stroke={LINHA} strokeWidth={23} strokeLinecap="round" /><path d="M22,-108 L60,-112" stroke="#292b45" strokeWidth={15} strokeLinecap="round" /><circle cx={67} cy={-112} r={9} fill="#d6d3c4" {...L} strokeWidth={3} />
        <path d="M-32,-122 C-40,-186 36,-196 34,-124 C20,-108 -20,-108 -32,-122 Z" fill="#383b5e" {...L} strokeWidth={4} /><path d="M-20,-128 C-22,-164 24,-166 23,-128 C12,-118 -10,-118 -20,-128 Z" fill="#0b0d1a" {...L} strokeWidth={3} />{[-8, 11].map((x) => <circle key={x} cx={x} cy={-139} r={4.6 + Math.sin(f / 9) * 0.7} fill="#fde047" />)}<path d="M-6,-122 q8,34 4,44 q-14,-14 -12,-44 Z" fill="#d6d3d1" {...L} strokeWidth={2.6} />
        <path d="M-108,-34 C-112,-54 -126,-60 -128,-70 C-108,-72 -98,-54 -90,-36 H86 C94,-54 106,-66 124,-64 C118,-50 112,-30 88,2 H-84 C-98,-6 -104,-18 -108,-34 Z" fill="#7a4a20" {...L} strokeWidth={4} /><path d="M-88,-18 H96" stroke="#5b3417" strokeWidth={4} />
        <g transform="translate(-58 -56)"><rect x={-21} y={-14} width={42} height={28} rx={2} fill="#fffaf0" {...L} strokeWidth={3} /><path d="M-21,-14 L0,4 L21,-14" fill="none" {...L} strokeWidth={3} /></g>
      </g>
      <path d={onda(-16, 0)} fill="#0e7490" fillOpacity={0.88} {...L} />
      <g transform="translate(78 -150)" {...L}>{[26, 17, 8].map((r, j) => <path key={r} d={`M${-r},0 A${r},${r} 0 0 1 ${r},0`} transform={`translate(0 ${j * 1.5})`} fill="none" stroke="#e2e8f0" strokeWidth={5} opacity={0.5 + 0.5 * Math.sin(f / 7 + j)} />)}<path d="M-20,-26 L20,6" stroke="#ef4444" strokeWidth={7} strokeLinecap="round" /></g>
    </g>
  );
};
const Nix: React.FC<P> = ({ f, v, a }) => {
  const o = (k: number) => Math.sin(f / 16 + k) * 7;
  return (
    <g>
      <path d={`M-134,4 C-150,-90 -108,-180 -40,-196 C0,-232 40,-206 48,-192 C112,-176 152,-90 134,4 Q110,${-14 + o(1)} 84,4 Q56,${-16 + o(2)} 28,4 Q0,${-16 + o(3)} -28,4 Q-56,${-16 + o(4)} -84,4 Q-110,${-14 + o(5)} -134,4 Z`} fill="#1e1b4b" {...L} strokeWidth={4} />
      {Array.from({ length: 26 }, (_, j) => <circle key={j} cx={semente(j) * 200 - 100} cy={-20 - semente(j + 30) * 130} r={j % 5 ? 1.8 : 3.2} fill="#e0e7ff" opacity={0.3 + 0.7 * Math.abs(Math.sin(f / 20 + j))} />)}
      {Array.from({ length: 2 + v * 2 }, (_, j) => { const x = -96 + semente(j + 7) * 192, y = -30 - semente(j + 19) * 84, fecha = (f + j * 37) % 120 < 9; return <g key={"e" + j} transform={`translate(${x} ${y})`}><ellipse rx={11} ry={fecha ? 1.6 : 7} fill="#fde047" {...L} strokeWidth={2} />{fecha ? null : <ellipse cx={Math.sin(f / 18) * 4} rx={2.4} ry={5.4} fill={LINHA} />}</g>; })}
      <g transform={`translate(2 ${-176 + Math.sin(f / 18) * 3}) scale(1.16)`}><path d="M-38,16 C-50,-50 50,-54 40,16 C30,40 -28,40 -38,16 Z" fill="#312e81" {...L} strokeWidth={3.4} /><Cabeca f={f} tr={{ manto: "#1e1b4b", cabelo: "#0f0e2a", estilo: "longo", pele: "#b9b6e3", cabeca: "estrelas" }} a={{ testa: 0.2, boca: a * 0.5, olhar: Math.sin(f / 30) }} /></g>
      {[-1, 1].map((d) => <text key={d} x={d * 104} y={-196 + Math.sin(f / 11 + d) * 8} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={44} fill="#a5b4fc" stroke={LINHA} strokeWidth={6} paintOrder="stroke">?</text>)}
    </g>
  );
};

const TODOS: Record<string, React.FC<P>> = { ssd_disco: Cronos, ram_oom: Tifao, timeout: Sisifo, loop_repeticao: Ixion, download_modelo: Tantalo, modelo_incompativel_400: Piritoo, auth_permissao: Campe, escalonamento_bloqueado: Aloadas, contexto_estouro: Danaides, json_invalido: Quimera, git_worktree: Hidra, codigo_teste: Furias, rede_http: Caronte, gateway_reinicio: Ticio, desconhecido: Nix };
export const Morador: React.FC<P & { tipo: string }> = React.memo(({ tipo, ...p }) => { const M = TODOS[tipo] ?? Nix; return <M {...p} />; });

/** Briareu, o carcereiro de cem braços: as mãos saem da parede e seguram as correntes de quem está quieto. */
export const Briareu: React.FC<{ f: number; w: number; puxa: number }> = ({ f, w, puxa }) => (
  <g strokeLinecap="round">{[0, 1, 2].flatMap((j) => [-1, 1].map((d) => {
    const b = { x: d * (w / 2 - 8), y: -232 + j * 84 }, m = { x: d * (w / 2 - 62 + puxa * 8 + Math.sin(f / 17 + j) * 3), y: -206 + j * 62 }, c = { x: d * -16, y: -118 + j * 40 };
    return <g key={`${j}${d}`}><path d={`M${m.x},${m.y} Q${(m.x + c.x) / 2},${(m.y + c.y) / 2 + 16 - puxa * 12} ${c.x},${c.y}`} fill="none" stroke={LINHA} strokeWidth={12} /><path d={`M${m.x},${m.y} Q${(m.x + c.x) / 2},${(m.y + c.y) / 2 + 16 - puxa * 12} ${c.x},${c.y}`} fill="none" stroke="#cbd5e1" strokeWidth={6} strokeDasharray="10 7" /><path d={`M${b.x},${b.y} L${m.x},${m.y}`} stroke={LINHA} strokeWidth={31} /><path d={`M${b.x},${b.y} L${m.x},${m.y}`} stroke="#b98a74" strokeWidth={23} /><circle cx={m.x} cy={m.y} r={17} fill="#c99a83" stroke={LINHA} strokeWidth={3.5} /><path d={`M${m.x - d * 7},${m.y - 9} v17 M${m.x - d * 14},${m.y - 6} v12`} stroke={LINHA} strokeWidth={2.6} /></g>;
  }))}</g>
);
