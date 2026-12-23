import React from "react";
import { LINHA, OURO, PX } from "../mito/Palco";
import { Chamas, Templo } from "../mito/oficios/pecas";
import { Heroi } from "../mito/oficios/Heroi";
import { montarAgente, type ArmaReal } from "./agentes";
import { montar as montarBicho } from "./corpos";
import { perfil } from "./avatares";

// Na oficina cada agente faz a FAÇANHA dele na mitologia, e ela anda com o que está acontecendo de verdade:
// cada trecho de texto que o modelo gera é um passo (um machado, uma estrela, um olho…). Antes do primeiro trecho ele
// se prepara; só termina quando a tarefa termina. Falhou, a façanha dá errado. (pedido do Felipe, 17/12/2026)
// Caixa da cena: 430 x 300; o chão fica em 268 e embaixo corre o texto ao vivo.

export const CENA_W = 430, CENA_H = 300;
const CHAO = 268, MONO = '"JetBrains Mono", monospace';
const TRECHO = 85;                       // caracteres por passo (tarefa comum: ~1.000 caracteres, uns 12 passos)
type Pt = { x: number; y: number };
export type Vivo = { task_id?: string; tail: string; chars: number; prevChars: number; t: number; entradas?: string[] };
/** o texto ao vivo parece código? (cerca ```, palavras-chave, muitas chaves e ponto e vírgula) */
export const pareceCodigo = (txt?: string) => {
  if (!txt) return false;
  if (/```/.test(txt)) return true;
  const sinais = (txt.match(/\b(def|function|const|let|import|from|class|return|public|static|async|await|elif|lambda)\b|=>|\);|\{\s*$|^\s{2,}\S/gm) || []).length;
  return sinais >= 4;
};

/** Passos dados até agora, com fração; anda macio entre uma leitura e outra (o painel lê a cada ~0,8 s). */
export function passosDe(v: Vivo | undefined, agora = Date.now()): number {
  if (!v) return 0;
  if (!v.chars && v.entradas?.length) return v.entradas.length;      // vetorizar não gera texto: conta as entradas
  return (v.prevChars + (v.chars - v.prevChars) * Math.min(1, Math.max(0, (agora - v.t) / 800))) / TRECHO;
}

type Ato = { f: number; n: number; /** ainda não saiu texto */ prep: boolean; ok: boolean; mal: boolean; /** 0..1 do desfecho */ q: number; eu: (o: Eu, obj?: React.ReactNode) => React.ReactNode };
type Eu = { x: number; chao?: number; maoD: Pt; maoE: Pt; olhar?: Pt; olhos?: string; boca?: number; lean?: number; pulo?: number; k?: number };
const C = { stroke: LINHA, strokeWidth: 3, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };
const s = Math.sin, lerp = (a: number, b: number, t: number) => a + (b - a) * t, lim = (x: number) => Math.max(0, Math.min(1, x));
/** cresce a cada passo e nunca chega ao fim sozinho; quem completa é o fim da tarefa */
const cresce = (a: Ato, ritmo = 7) => { const v = 1 - Math.exp(-a.n / ritmo); return a.ok ? lerp(v, 1, a.q) : a.mal ? v * (1 - a.q) : v; };
const feitos = (a: Ato, total: number) => (a.ok ? Math.max(Math.floor(a.n) % total, Math.ceil(a.q * total)) : Math.floor(a.n) % total);
const Fundo: React.FC<{ ceu: string; chao: string }> = ({ ceu, chao }) => <g><rect x={-60} y={-80} width={CENA_W + 120} height={CENA_H + 90} fill={ceu} /><rect x={-60} y={CHAO - 14} width={CENA_W + 120} height={60} fill={chao} /></g>;
const centro = { x: 215, y: 90 };

// ---------------------------------------------------------------- Odisseu: a flecha pelos doze machados
const odisseu = (a: Ato) => {
  const N = 12, ax = (k: number) => 158 + k * 17, y = 158, fr = a.n % N, vez = Math.floor(a.n / N);
  const solta = !a.prep, alvo = { x: 396, y };
  const noAr = solta ? lerp(124, ax(N - 1) + 10, fr / N) : 0;
  const ponta = a.ok ? lerp(noAr, alvo.x, lim(a.q * 2.2)) : noAr, cai = a.mal ? a.q : 0;
  const puxa = a.prep ? 12 + 10 * lim((s(a.f / 22) + 1) / 2) : 0;
  const arco = { x: 112, y };
  const flecha = (x: number, yy: number, g = 0) => <g transform={`translate(${x} ${yy}) rotate(${g})`}><line x1={-46} x2={0} stroke={LINHA} strokeWidth={5} /><line x1={-46} x2={0} stroke="#b07a3a" strokeWidth={2.4} /><polygon points="10,0 -2,-5 -2,5" fill="#e2e8f0" {...C} strokeWidth={2} /><path d="M-46,0 l-8,-6 h8 l6,6 l-6,6 h-8 Z" fill="#dc2626" {...C} strokeWidth={1.6} /></g>;
  return (
    <g>
      <Fundo ceu="#f6dfb4" chao="#b98a56" />
      {[40, 150, 260, 370].map((x) => <g key={x} opacity={0.5}><rect x={x} y={28} width={20} height={CHAO - 42} fill="#e8cf9d" /><rect x={x - 6} y={22} width={32} height={10} fill="#d9b979" /></g>)}
      {/* alvo, com as flechas das voltas anteriores */}
      <g transform={`translate(${alvo.x + 10} ${y})`}><rect x={-3} y={0} width={8} height={CHAO - y} fill="#7a4a20" {...C} /><ellipse rx={13} ry={34} fill="#fff" {...C} /><ellipse rx={9} ry={23} fill="#dc2626" /><ellipse rx={5} ry={12} fill="#fff" /><ellipse rx={2.5} ry={5} fill="#dc2626" /></g>
      {Array.from({ length: Math.min(4, vez) }, (_, k) => <g key={k}>{flecha(alvo.x, y - 18 + k * 12)}</g>)}
      {/* os doze machados: o olho de cada um vira ouro quando a flecha passa */}
      {Array.from({ length: N }, (_, k) => { const passou = solta && ponta > ax(k), agora = passou && ponta - ax(k) < 14; return (
        <g key={k} transform={`translate(${ax(k)} ${y}) rotate(${agora ? s(a.f * 1.5) * 3 : 0} 0 ${CHAO - y})`}>
          <rect x={-2.5} y={9} width={5} height={CHAO - y - 9} fill="#7a4a20" {...C} strokeWidth={2} /><path d="M-6,-9 Q-15,-26 -8,-34 Q0,-26 8,-34 Q15,-26 6,-9 Z" fill={passou ? "#fde68a" : "#b8c4d4"} {...C} strokeWidth={2} />
          <ellipse rx={6} ry={10} fill="none" stroke={LINHA} strokeWidth={6.5} /><ellipse rx={6} ry={10} fill="none" stroke={passou ? OURO : "#94a3b8"} strokeWidth={3} /></g>); })}
      {a.eu({ x: 64, maoD: arco, maoE: solta ? { x: 78, y: y + 2 } : { x: 100 - puxa, y }, olhar: { x: 400, y }, olhos: "foco", boca: a.ok ? 0.6 : 0 }, (
        <g><path d={`M${arco.x - 10},${y - 48} Q${arco.x + 16},${y - 24} ${arco.x + 4},${y} Q${arco.x + 16},${y + 24} ${arco.x - 10},${y + 48}`} fill="none" stroke={LINHA} strokeWidth={9} /><path d={`M${arco.x - 10},${y - 48} Q${arco.x + 16},${y - 24} ${arco.x + 4},${y} Q${arco.x + 16},${y + 24} ${arco.x - 10},${y + 48}`} fill="none" stroke="#c98a3a" strokeWidth={4.5} />
          <path d={`M${arco.x - 10},${y - 48} L${a.prep ? 100 - puxa : arco.x - 10},${y} L${arco.x - 10},${y + 48}`} fill="none" stroke="#fffaf0" strokeWidth={2} /></g>))}
      {a.prep ? flecha(146 - puxa, y) : flecha(ponta, y + s(a.f / 1.8) * 1.2 + cai * cai * (CHAO - y - 4), cai * 70)}
      {solta && !a.mal && ponta < alvo.x - 4 ? [0, 1, 2].map((k) => <line key={k} x1={ponta - 60 - k * 5} x2={ponta - 76 - k * 9} y1={y - 7 + k * 7} y2={y - 7 + k * 7} stroke="#fff" strokeWidth={2.5} opacity={0.8} />) : null}
    </g>
  );
};

// ---------------------------------------------------------------- Atlas: sustenta o céu, e as estrelas acendem
const ESTRELAS: Pt[] = [[-44, 10], [-30, -26], [-6, -44], [20, -34], [44, -12], [34, 18], [10, 8], [-14, -8], [-26, 30], [2, 40], [28, 42], [52, 4]].map(([x, y]) => ({ x: x!, y: y! }));
const atlas = (a: Ato) => {
  const N = ESTRELAS.length, acesas = a.prep ? 0 : a.ok ? N : feitos(a, N), forca = a.prep ? 1 : 0.4, desce = a.mal ? a.q * 34 : a.ok ? -a.q * 8 : s(a.f / 12) * 2.5 + (a.prep ? 8 : 0);
  const g = { x: 215, y: 50 + desce }, treme = s(a.f * 1.3) * forca;
  return (
    <g>
      <Fundo ceu="#1e1b4b" chao="#3f6212" />
      {Array.from({ length: 22 }, (_, k) => <circle key={k} cx={(k * 97) % 430} cy={14 + ((k * 53) % 190)} r={1.4} fill="#fff" opacity={0.3 + 0.4 * Math.abs(s(a.f / 20 + k))} />)}
      <path d={`M0,${CHAO - 14} L60,206 L110,${CHAO - 14} M320,${CHAO - 14} L380,196 L430,${CHAO - 14}`} fill="#312e81" />
      {a.eu({ x: 215 + treme, k: 0.62, maoD: { x: 260, y: g.y + 52 }, maoE: { x: 170, y: g.y + 52 }, olhar: centro, olhos: a.mal ? "susto" : "foco", boca: a.prep || a.mal ? 0.5 : 0.1 })}
      <g transform={`translate(${g.x + treme} ${g.y}) rotate(${a.mal ? a.q * 16 : 0})`}>
        <circle r={66} fill="#312e81" stroke={LINHA} strokeWidth={4} /><circle r={66} fill="none" stroke={OURO} strokeWidth={2} /><ellipse rx={66} ry={20} fill="none" stroke={OURO} strokeWidth={2.4} opacity={0.6} /><ellipse rx={22} ry={66} fill="none" stroke={OURO} strokeWidth={2} opacity={0.4} />
        {ESTRELAS.slice(1, acesas).map((e, k) => <line key={k} x1={ESTRELAS[k]!.x} y1={ESTRELAS[k]!.y} x2={e.x} y2={e.y} stroke="#fde68a" strokeWidth={1.6} opacity={0.8} />)}
        {ESTRELAS.map((e, k) => { const on = k < acesas, cai = a.mal && on ? a.q * 120 : 0; return <path key={k} transform={`translate(${e.x} ${e.y + cai}) scale(${on ? 1.1 + 0.2 * s(a.f / 5 + k) : 0.5})`} d="M0,-9 L2.4,-2.8 L9,-2.4 L4,1.8 L5.6,8.2 L0,4.6 L-5.6,8.2 L-4,1.8 L-9,-2.4 L-2.4,-2.8 Z" fill={on ? "#fde047" : "#6366f1"} stroke={LINHA} strokeWidth={1.2} />; })}
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- Sócrates: pergunta até a ideia nascer no outro
const socrates = (a: Ato) => {
  const t = a.n % 1, vai = t < 0.5, u = vai ? t * 2 : (t - 0.5) * 2, N = 8, ideias = a.prep ? 0 : feitos(a, N), bx = vai ? lerp(140, 292, u) : lerp(292, 140, u), by = 128 - s(u * Math.PI) * 34;
  return (
    <g>
      <Fundo ceu="#fdeccb" chao="#d8c19a" />
      <g opacity={0.6}><Templo x={215} y={CHAO - 12} s={1.5} cor="#c2622d" aceso={false} f={a.f} /></g>
      {Array.from({ length: N }, (_, k) => <g key={k} transform={`translate(${75 + k * 40} 44)`}><path d="M-9,4 Q-13,-12 0,-14 Q13,-12 9,4 L5,10 H-5 Z" fill={k < ideias ? "#fde047" : "#efe3c8"} {...C} strokeWidth={2.2} /><rect x={-5} y={10} width={10} height={5} fill="#94a3b8" {...C} strokeWidth={1.6} />{k < ideias ? <circle r={19 + s(a.f / 6 + k) * 2} fill="#fde047" opacity={0.25} /> : null}</g>)}
      {a.eu({ x: 88, maoD: a.prep ? { x: 100, y: 158 } : { x: 146, y: 148 + (vai ? s(a.f / 4) * 5 : 0) }, maoE: { x: 66, y: 200 }, olhar: { x: 340, y: 120 }, boca: vai && !a.prep ? 0.2 + Math.abs(s(a.f / 3)) * 0.5 : 0 })}
      <g transform={`translate(340 ${CHAO}) scale(-0.66 0.66)`}><Heroi f={a.f + 40} tr={{ manto: "#0e7490", cabelo: "#78350f", tunica: "#fff7ed" }} a={{ mao: a.ok ? { x: 60, y: -215 } : { x: 14, y: -178 }, maoE: { x: -44, y: -90 }, testa: vai ? 0.8 : 0, boca: !vai && !a.prep ? 0.4 : 0, inclina: 0, olhar: 1, feliz: a.ok }} /></g>
      {a.prep ? <text x={128} y={120} fontSize={26} fontWeight={900} fill="#b45309">…</text> : a.mal ? <text x={215} y={130} textAnchor="middle" fontSize={40} fontWeight={900} fill="#dc2626">?!</text>
        : <g transform={`translate(${bx} ${by})`}><circle r={17} fill={vai ? "#b45309" : "#16a34a"} {...C} /><text y={8} textAnchor="middle" fontSize={23} fontWeight={900} fill="#fff">{vai ? "?" : "!"}</text></g>}
    </g>
  );
};

// ---------------------------------------------------------------- Hermes: voa de templo em templo com as mensagens
const hermes = (a: Ato) => {
  const t = (a.n / 2) % 2, ida = t < 1, u = ida ? t : 2 - t, x = a.prep ? 96 : lerp(96, 334, u), y = (a.prep ? CHAO - 2 : 214 - s(u * Math.PI) * 44) + s(a.f / 7) * 4 + (a.mal ? a.q * 50 : 0), entregues = Math.floor(a.n / 4 + 0.5) + (a.ok ? 1 : 0);
  const carta = <g><rect x={-13} y={-9} width={26} height={18} fill="#fff7dc" {...C} strokeWidth={2.2} /><path d="M-13,-9 L0,3 L13,-9" fill="none" {...C} strokeWidth={2} /></g>, dir = ida ? 1 : -1;
  return (
    <g>
      <Fundo ceu="#bae6fd" chao="#65a30d" />
      {[0, 1, 2, 3].map((k) => { const cx = ((k * 130 - a.f * (a.prep ? 0.3 : 1.2)) % 520 + 520) % 520 - 40; return <g key={k} fill="#fff" opacity={0.85}><ellipse cx={cx} cy={50 + (k % 2) * 40} rx={34} ry={11} /><ellipse cx={cx + 10} cy={42 + (k % 2) * 40} rx={18} ry={12} /></g>; })}
      <Templo x={42} y={CHAO} s={0.72} cor="#0891b2" f={a.f} /><Templo x={388} y={CHAO} s={0.72} cor="#c026d3" aceso={entregues > 0} f={a.f} />
      {Array.from({ length: Math.min(8, entregues) }, (_, k) => <g key={k} transform={`translate(${330 + (k % 2) * 8} ${CHAO - 8 - k * 9}) scale(0.8)`}>{carta}</g>)}
      <g transform={`translate(${x} 0) scale(${dir} 1) translate(${-x} 0) rotate(${a.prep ? 0 : 12} ${x} ${y})`}>
        {a.prep ? null : [0, 1, 2].map((k) => <line key={k} x1={x - 50 - k * 8} x2={x - 76 - k * 10} y1={y - 90 + k * 26} y2={y - 90 + k * 26} stroke="#fff" strokeWidth={3} opacity={0.8} />)}
        {a.eu({ x, chao: y, k: 0.54, maoD: { x: x + 50, y: y - 92 }, maoE: { x: x - 36, y: y - 50 }, olhar: { x: x + 99, y }, olhos: a.mal ? "susto" : "foco" }, a.mal ? null : ida || a.prep ? <g transform={`translate(${x + 54} ${y - 98})`}>{carta}</g> : null)}
        {[-1, 1].map((d) => <path key={d} d={`M${x + d * 10},${y - 2} q${-18},${-14 + s(a.f / 1.6) * 9} ${-30},${-4} q8,8 30,8 Z`} fill="#fff" {...C} strokeWidth={2} />)}
      </g>
      {a.mal ? <g transform={`translate(${x + 40} ${lerp(y - 80, CHAO - 8, a.q)}) rotate(${a.q * 200})`}>{carta}</g> : null}
    </g>
  );
};

// ---------------------------------------------------------------- Héstia: alimenta o fogo sagrado do lar
const hestia = (a: Ato) => {
  const t = a.n % 1, fogo = cresce(a), leva = !a.prep && t < 0.7, h = leva ? { x: lerp(150, 252, t / 0.7), y: 196 - s((t / 0.7) * Math.PI) * 26 } : { x: 150, y: 206 };
  return (
    <g>
      <Fundo ceu={`rgb(${lerp(70, 150, fogo)},${lerp(40, 84, fogo)},${lerp(40, 46, fogo)})`} chao="#5a3214" />
      <circle cx={290} cy={190} r={60 + fogo * 120 + s(a.f / 5) * 5} fill="#fbbf24" opacity={0.12 + fogo * 0.16} />
      {Array.from({ length: 6 }, (_, k) => <rect key={k} x={20 + (k % 3) * 24} y={CHAO - 14 - Math.floor(k / 3) * 13} width={24} height={12} rx={5} fill="#8a5a34" {...C} strokeWidth={2} />)}
      <path d={`M226,${CHAO} H354 L340,${CHAO - 44} H240 Z`} fill="#94a3b8" {...C} /><path d={`M234,${CHAO - 44} H346 V${CHAO - 54} H234 Z`} fill="#cbd5e1" {...C} />
      <g transform={`translate(290 ${CHAO - 54})`}>{a.mal && a.q > 0.5 ? [0, 1, 2].map((k) => <circle key={k} cx={s(a.f / 9 + k) * 10} cy={-14 - ((a.f + k * 15) % 50)} r={9} fill="#cbd5e1" opacity={0.5} />) : <Chamas f={a.f} s={0.45 + fogo * 1.75} />}</g>
      {a.eu({ x: 100, maoD: h, maoE: { x: 70, y: 200 }, olhar: { x: 290, y: 180 }, boca: a.ok ? 0.4 : 0 }, leva ? <rect x={h.x - 4} y={h.y - 8} width={34} height={12} rx={5} fill="#8a5a34" {...C} strokeWidth={2.4} /> : null)}
    </g>
  );
};

// ---------------------------------------------------------------- Égide: o escudo da Medusa transforma a flecha em pedra
const egide = (a: Ato) => {
  const t = a.n % 1, bate = !a.prep && t > 0.6, pedras = Math.min(14, Math.floor(a.n)), e = { x: 172, y: 168 }, fx = t < 0.6 ? lerp(430, e.x + 36, t / 0.6) : e.x + 36 + (t - 0.6) * 60, fy = t < 0.6 ? 168 : 168 + Math.pow((t - 0.6) / 0.4, 2) * 90;
  return (
    <g>
      <Fundo ceu="#ddd6fe" chao="#7c6f9c" />
      {[300, 350, 400].map((x, k) => <g key={x} opacity={0.35}><path d={`M${x - 14},${CHAO - 14} V190 q14,-18 28,0 V${CHAO - 14} Z`} fill="#4c1d95" /><line x1={x + 16} x2={x + 16} y1={150 + k * 6} y2={CHAO - 14} stroke="#4c1d95" strokeWidth={4} /></g>)}
      {Array.from({ length: pedras }, (_, k) => <g key={k} transform={`translate(${216 + (k % 7) * 15} ${CHAO - 4 - Math.floor(k / 7) * 11}) rotate(${(k * 37) % 50 - 25})`}><rect x={-17} y={-3.5} width={34} height={7} rx={2} fill="#a8a29e" {...C} strokeWidth={2} /></g>)}
      {a.prep || a.ok ? null : <g transform={`translate(${fx} ${fy}) rotate(${bate ? (t - 0.6) * 140 : 0})`}><line x1={0} x2={44} stroke={LINHA} strokeWidth={6} /><line x1={0} x2={44} stroke={bate ? "#a8a29e" : "#b07a3a"} strokeWidth={3} /><polygon points="-11,0 2,-6 2,6" fill={bate ? "#a8a29e" : "#e2e8f0"} {...C} strokeWidth={2} /></g>}
      {a.eu({ x: 92, maoD: { x: e.x - 8 - (bate ? (1 - t) * 14 : 0), y: e.y }, maoE: { x: 66, y: 196 }, olhar: { x: 400, y: 160 }, olhos: "foco" })}
      <g transform={`translate(${e.x - (bate ? (1 - t) * 14 : 0)} ${e.y}) rotate(${a.mal ? a.q * 60 : 0})`}>
        {bate || a.ok ? [0, 1].map((k) => <circle key={k} r={48 + ((a.f * 2 + k * 18) % 36)} fill="none" stroke="#a855f7" strokeWidth={3} opacity={0.5} />) : null}
        <ellipse rx={36} ry={46} fill="#b45309" {...C} strokeWidth={4} /><ellipse rx={29} ry={38} fill={OURO} {...C} strokeWidth={2} />
        {Array.from({ length: 9 }, (_, k) => { const g = Math.PI * (1 + k / 8); return <path key={k} d={`M${Math.cos(g) * 13},${Math.sin(g) * 14} q${Math.cos(g) * 10 + s(a.f / 5 + k) * 5},${Math.sin(g) * 6} ${Math.cos(g) * 13},${Math.sin(g) * 17}`} fill="none" stroke="#15803d" strokeWidth={5} strokeLinecap="round" />; })}
        <ellipse rx={15} ry={18} fill="#86efac" {...C} strokeWidth={2.4} />{[-6, 6].map((x) => <g key={x}><circle cx={x} cy={-3} r={4.4} fill={bate ? "#f0abfc" : "#fff"} stroke={LINHA} strokeWidth={1.8} /><circle cx={x} cy={-3} r={1.6} fill={LINHA} /></g>)}<path d="M-6,8 h12 l-3,5 h-6 Z" fill="#7f1d1d" stroke={LINHA} strokeWidth={1.6} />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- Argos: os olhos se abrem um a um vigiando Io
const argos = (a: Ato) => {
  const N = 14, ab = a.prep ? 0 : a.ok ? N : feitos(a, N), io = 310 + s(a.f / 60) * 26 + (a.mal ? a.q * 130 : 0);
  return (
    <g>
      <Fundo ceu="#064e3b" chao="#4d7c0f" />
      {Array.from({ length: N }, (_, k) => { const x = 30 + (k % 7) * 62 + (k > 6 ? 18 : 0), y = k > 6 ? 92 : 46, on = k < ab && !(a.mal && a.q > 0.3), alvo = Math.atan2(210 - y, io - x); return (
        <g key={k} transform={`translate(${x} ${y})`}><ellipse rx={22} ry={on ? 13 : 2.4} fill={on ? "#fff" : "#10b981"} {...C} strokeWidth={2.6} />{on ? <g><circle cx={Math.cos(alvo) * 8} cy={Math.sin(alvo) * 5} r={7.5} fill="#10b981" stroke={LINHA} strokeWidth={2} /><circle cx={Math.cos(alvo) * 9} cy={Math.sin(alvo) * 6} r={3.2} fill={LINHA} /></g> : null}</g>); })}
      {/* Io, a novilha branca */}
      <g transform={`translate(${io} ${CHAO})`} {...C}><path d="M-34,-18 V0 M-20,-18 V0 M20,-18 V0 M32,-18 V0" stroke={LINHA} strokeWidth={8} /><ellipse cy={-34} rx={42} ry={22} fill="#fff" /><path d="M-16,-46 q10,14 22,2 Z M18,-28 q10,-8 16,4 Z" fill="#d6d3d1" stroke="none" /><g transform={`translate(-46 ${-40 + Math.max(0, s(a.f / 18)) * 18})`}><path d="M2,-14 q-6,-12 2,-18 M14,-14 q8,-10 4,-18" fill="none" stroke={OURO} strokeWidth={5} /><ellipse rx={17} ry={14} fill="#fff" /><ellipse cx={-11} cy={5} rx={9} ry={7} fill="#fda4af" /><circle cx={-1} cy={-4} r={2.4} fill={LINHA} /></g></g>
      {a.eu({ x: 96, maoD: a.prep ? { x: 112, y: 206 } : { x: 124, y: 126 }, maoE: { x: 72, y: 204 }, olhar: { x: io, y: 200 }, olhos: a.mal ? "susto" : "foco" })}
    </g>
  );
};

// ---------------------------------------------------------------- Mnemósine: a fonte da memória enche as nove ânforas das Musas
const mnemosine = (a: Ato) => {
  const N = 9, m = a.n % N, atual = Math.floor(m), x = (k: number) => 172 + k * 27, alvo = a.prep ? 138 : x(atual) - 8;
  return (
    <g>
      <Fundo ceu="#312e81" chao="#4c1d95" />
      {Array.from({ length: 14 }, (_, k) => <text key={k} x={(k * 67) % 430} y={26 + ((k * 41) % 100)} fontSize={12} fill="#c4b5fd" opacity={0.3 + 0.5 * Math.abs(s(a.f / 15 + k))}>✦</text>)}
      {a.eu({ x: alvo - 58, maoD: { x: alvo - 10, y: 172 }, maoE: { x: alvo - 84, y: 196 }, olhar: { x: alvo, y: 220 }, olhos: a.mal ? "susto" : "foco" }, (
        <g transform={`translate(${alvo - 4} 168) rotate(${a.prep || a.ok || a.mal ? 0 : 62})`}><path d="M-11,-12 H11 L8,16 H-8 Z" fill="#a78bfa" {...C} strokeWidth={2.6} /></g>))}
      {Array.from({ length: N }, (_, k) => { const nv = a.ok ? Math.max(a.q, k < atual ? 1 : 0) : k < atual ? 1 : k === atual && !a.prep ? m - atual : 0; return (
        <g key={k} transform={`translate(${x(k)} ${CHAO - 4}) rotate(${a.mal ? a.q * 80 * (k % 2 ? 1 : -1) : 0})`}>
          <path d="M-5,-44 H5 V-36 Q12,-30 11,-18 Q9,-4 5,0 H-5 Q-9,-4 -11,-18 Q-12,-30 -5,-36 Z" fill="#e9a06b" {...C} strokeWidth={2.4} /><rect x={-8} y={-5 - nv * 26} width={16} height={nv * 26} rx={3} fill="#67e8f9" />{nv > 0.98 ? <text y={-52 + s(a.f / 8 + k) * 3} textAnchor="middle" fontSize={15} fill="#fde047">★</text> : null}</g>); })}
      {a.prep || a.mal || a.ok ? null : <path d={`M${alvo + 6},174 Q${x(atual)},182 ${x(atual)},${CHAO - 46}`} fill="none" stroke="#67e8f9" strokeWidth={5 + s(a.f / 2)} strokeLinecap="round" />}
    </g>
  );
};

// ---------------------------------------------------------------- Nêmesis: pesa cada ato até a balança ficar justa
const nemesis = (a: Ato) => {
  const k = Math.floor(a.n), t = a.n % 1, pende = (k % 2 ? 1 : -1) * (1 - lim(t * 1.4)) * 15, ang = a.prep ? s(a.f / 20) * 5 : a.ok ? pende * (1 - a.q) : a.mal ? a.q * 30 : pende, rad = (ang * Math.PI) / 180, c = { x: 278, y: 88 }, L = 86;
  const moedas = (n: number) => Array.from({ length: Math.min(10, n) }, (_, j) => <ellipse key={j} cx={(j % 3) * 12 - 12} cy={-5 - Math.floor(j / 3) * 7} rx={8} ry={4} fill={OURO} {...C} strokeWidth={1.8} />);
  return (
    <g>
      <Fundo ceu="#fbcfe8" chao="#9d5c7d" />
      <g transform={`translate(52 72) rotate(${a.f * (a.prep ? 0.3 : 1)})`} opacity={0.5}><circle r={34} fill="none" stroke="#9d174d" strokeWidth={7} />{[0, 60, 120].map((g) => <line key={g} x1={-32} x2={32} stroke="#9d174d" strokeWidth={4} transform={`rotate(${g})`} />)}</g>
      <rect x={c.x - 5} y={c.y} width={10} height={CHAO - c.y - 4} fill={OURO} {...C} /><path d={`M${c.x - 40},${CHAO} Q${c.x},${CHAO - 26} ${c.x + 40},${CHAO} Z`} fill={OURO} {...C} />
      <g><line x1={c.x - Math.cos(rad) * L} y1={c.y - Math.sin(rad) * L} x2={c.x + Math.cos(rad) * L} y2={c.y + Math.sin(rad) * L} stroke={LINHA} strokeWidth={11} strokeLinecap="round" /><line x1={c.x - Math.cos(rad) * L} y1={c.y - Math.sin(rad) * L} x2={c.x + Math.cos(rad) * L} y2={c.y + Math.sin(rad) * L} stroke={OURO} strokeWidth={5} strokeLinecap="round" /><circle cx={c.x} cy={c.y} r={9} fill={a.ok ? "#22c55e" : "#ec4899"} {...C} /></g>
      {[-1, 1].map((d) => { const p = { x: c.x + d * Math.cos(rad) * L, y: c.y + d * Math.sin(rad) * L }; return <g key={d} transform={`translate(${p.x} ${p.y})`}><path d="M0,0 L-30,64 M0,0 L30,64" stroke={LINHA} strokeWidth={2.4} /><g transform="translate(0 64)">{moedas(Math.floor((k + (d > 0 ? 0 : 1)) / 2))}</g><path d="M-36,64 H36 Q28,86 0,86 Q-28,86 -36,64 Z" fill={OURO} {...C} /></g>; })}
      {a.eu({ x: 88, maoD: a.prep ? { x: 108, y: 180 } : t < 0.3 ? { x: lerp(120, 160, t / 0.3), y: 136 } : { x: 130, y: 160 }, maoE: { x: 62, y: 204 }, olhar: c, olhos: a.mal ? "susto" : "foco" }, !a.prep && t < 0.3 ? <ellipse cx={lerp(124, 168, t / 0.3)} cy={124} rx={9} ry={5} fill={OURO} {...C} strokeWidth={2} /> : null)}
    </g>
  );
};

// ---------------------------------------------------------------- Arquimedes: com a alavanca, ergue o mundo
const arquimedes = (a: Ato) => {
  const v = cresce(a, 6), t = a.n % 1, forca = a.prep ? 0 : s(Math.min(1, t * 2) * Math.PI) * 1.4, ang = lerp(-15, 13, v) - forca, p = { x: 252, y: CHAO - 46 }, rad = (ang * Math.PI) / 180;
  const esq = { x: p.x - Math.cos(rad) * 150, y: p.y + Math.sin(rad) * 150 }, dir = { x: p.x + Math.cos(rad) * 106, y: p.y - Math.sin(rad) * 106 };
  return (
    <g>
      <Fundo ceu="#e0f2fe" chao="#94a3b8" />
      {[0, 1, 2, 3, 4, 5].map((k) => <line key={k} x1={0} x2={430} y1={30 + k * 38} y2={30 + k * 38} stroke="#7dd3fc" strokeWidth={1} opacity={0.6} />)}{Array.from({ length: 11 }, (_, k) => <line key={k} x1={k * 42} x2={k * 42} y1={0} y2={CHAO - 14} stroke="#7dd3fc" strokeWidth={1} opacity={0.6} />)}
      <text x={300} y={34} fontFamily={MONO} fontSize={13} fill="#0369a1">F₁·d₁ = F₂·d₂</text>
      <polygon points={`${p.x - 26},${CHAO - 4} ${p.x + 26},${CHAO - 4} ${p.x},${p.y + 2}`} fill="#f59e0b" {...C} />
      <line x1={esq.x} y1={esq.y} x2={dir.x} y2={dir.y} stroke={LINHA} strokeWidth={14} strokeLinecap="round" /><line x1={esq.x} y1={esq.y} x2={dir.x} y2={dir.y} stroke="#a16207" strokeWidth={8} strokeLinecap="round" />
      <g transform={`translate(${dir.x} ${dir.y - 45 + (a.mal ? a.q * 10 : 0)}) rotate(${a.f * 0.4})`}><circle r={39} fill="#38bdf8" {...C} strokeWidth={4} /><path d="M-30,-12 q14,-16 28,-6 q8,10 -6,14 q-4,14 -14,10 Z M8,6 q16,-8 22,4 q-6,18 -18,16 Z M2,-34 q16,0 22,12 q-12,6 -20,-2 Z" fill="#22c55e" stroke={LINHA} strokeWidth={1.8} /></g>
      {a.eu({ x: 96 - v * 6, maoD: { x: esq.x + 22, y: esq.y - 4 }, maoE: { x: esq.x + 2, y: esq.y - 2 }, lean: a.prep ? 0 : 8, olhar: dir, olhos: a.mal ? "susto" : "foco", boca: forca > 0.7 || a.ok ? 0.5 : 0 })}
      {a.ok ? <text x={130} y={64} fontFamily={PX} fontSize={14} fill="#b45309">EUREKA!</text> : null}
    </g>
  );
};

// ---------------------------------------------------------------- Deméter: o trigal cresce por onde ela passa
const demeter = (a: Ato) => {
  const v = cresce(a, 6), N = 17, t = a.n % 1, inverno = a.mal ? a.q : a.prep ? 0.25 : 0;
  return (
    <g>
      <Fundo ceu={inverno > 0.5 ? "#cbd5e1" : "#fef3c7"} chao="#7c4a1e" /><circle cx={360} cy={52} r={26} fill={inverno > 0.5 ? "#e2e8f0" : "#fbbf24"} />
      {Array.from({ length: N }, (_, k) => { const q = lim(v * 1.5 - (k / N) * 0.5), x = 158 + k * 16, h = 8 + q * (86 + (k % 3) * 12), w = s(a.f / 16 + k * 0.6) * 7 * q + inverno * 14, cor = inverno > 0.5 ? "#a8a29e" : q > 0.55 ? "#eab308" : "#65a30d"; return (
        <g key={k}><path d={`M${x},${CHAO} Q${x},${CHAO - h * 0.6} ${x + w},${CHAO - h}`} fill="none" stroke={LINHA} strokeWidth={5} /><path d={`M${x},${CHAO} Q${x},${CHAO - h * 0.6} ${x + w},${CHAO - h}`} fill="none" stroke={cor} strokeWidth={2.8} />
          {q > 0.35 ? [0, 1, 2, 3].map((j) => <ellipse key={j} cx={x + w + (j % 2 ? 4 : -4)} cy={CHAO - h + j * 6} rx={3.8} ry={6} fill={cor} stroke={LINHA} strokeWidth={1.4} />) : null}</g>); })}
      {a.ok ? Array.from({ length: 9 }, (_, k) => <text key={k} x={170 + k * 28} y={CHAO - 4} textAnchor="middle" fontSize={16} opacity={a.q} fill={["#ec4899", "#f43f5e", "#a855f7"][k % 3]}>✿</text>) : null}
      {a.eu({ x: 96, maoD: a.prep ? { x: 112, y: 206 } : { x: 138 + s(t * Math.PI) * 22, y: 170 - s(t * Math.PI) * 16 }, maoE: { x: 74, y: 196 }, olhar: { x: 300, y: 220 } })}
      {a.prep || a.ok || a.mal ? null : Array.from({ length: 7 }, (_, k) => <circle key={k} cx={156 + t * (40 + k * 26)} cy={158 - s(t * Math.PI) * (16 + (k * 13) % 34) + t * t * 100} r={2.8} fill="#fde68a" stroke={LINHA} strokeWidth={1} />)}
    </g>
  );
};

// ---------------------------------------------------------------- Prometeu: molda o homem no barro e lhe dá o fogo
const prometeu = (a: Ato) => {
  const v = a.mal ? 1 - Math.exp(-a.n / 6) : cresce(a, 6), y = CHAO - 34 - v * 136, t = s(a.f / 5);
  return (
    <g>
      <Fundo ceu="#fed7aa" chao="#7c2d12" /><circle cx={60} cy={60} r={30} fill="#fb923c" opacity={0.7} />
      <path d={`M250,${CHAO} H350 L340,${CHAO - 26} H260 Z`} fill="#78716c" {...C} /><ellipse cx={300} cy={CHAO - 27} rx={44} ry={8} fill="#a8a29e" {...C} />
      <clipPath id="barro"><rect x={220} y={y} width={170} height={CHAO - y - 26} /></clipPath>
      <g transform={a.mal ? `translate(0 ${a.q * 60}) rotate(${a.q * 24} 300 ${CHAO})` : undefined} opacity={a.mal ? 1 - a.q * 0.6 : 1}><g clipPath="url(#barro)">
        <g {...C} fill={a.ok ? "#f1c9a0" : "#b4754a"}><path d={`M286,${CHAO - 30} V${CHAO - 70} M314,${CHAO - 30} V${CHAO - 70}`} stroke={LINHA} strokeWidth={19} /><path d={`M286,${CHAO - 30} V${CHAO - 70} M314,${CHAO - 30} V${CHAO - 70}`} stroke={a.ok ? "#f1c9a0" : "#b4754a"} strokeWidth={13} />
          <path d={a.ok ? `M278,${CHAO - 122} L252,${CHAO - 156} M322,${CHAO - 122} L348,${CHAO - 156}` : `M278,${CHAO - 122} L266,${CHAO - 80} M322,${CHAO - 122} L334,${CHAO - 80}`} stroke={LINHA} strokeWidth={17} /><path d={a.ok ? `M278,${CHAO - 122} L252,${CHAO - 156} M322,${CHAO - 122} L348,${CHAO - 156}` : `M278,${CHAO - 122} L266,${CHAO - 80} M322,${CHAO - 122} L334,${CHAO - 80}`} stroke={a.ok ? "#f1c9a0" : "#b4754a"} strokeWidth={11} />
          <path d={`M274,${CHAO - 130} H326 L320,${CHAO - 64} H280 Z`} /><circle cx={300} cy={CHAO - 150} r={19} /></g>
        {[-7, 7].map((d) => <circle key={d} cx={300 + d} cy={CHAO - 152} r={2.8} fill={LINHA} />)}<path d={`M293,${CHAO - 142} q7,${a.ok ? 7 : 0} 14,0`} fill="none" stroke={LINHA} strokeWidth={2.4} /></g></g>
      {a.eu({ x: 150, maoD: a.ok ? { x: 262, y: 130 } : { x: 250 + t * 6, y: Math.max(112, y + 14) }, maoE: { x: 236 - t * 6, y: Math.max(140, y + 38) }, lean: 6, olhar: { x: 300, y }, olhos: "foco" }, a.ok ? <g transform="translate(268 120)"><Chamas f={a.f} s={0.5} /></g> : null)}
      {a.ok ? <g transform={`translate(300 ${CHAO - 92})`} opacity={a.q}><Chamas f={a.f} s={0.5} /></g> : null}
    </g>
  );
};

// ---------------------------------------------------------------- Zeus: raio a raio, prende Tifão debaixo do Etna
const olimpo = (a: Ato) => {
  const t = a.n % 1, raio = !a.prep && !a.mal && t < 0.35, preso = cresce(a, 7), b = { x: 322, y: 196 - (1 - preso) * 40 };
  return (
    <g>
      <Fundo ceu={raio ? "#64748b" : "#334155"} chao="#1f2937" />
      {[40, 150, 260, 370].map((x, k) => <ellipse key={x} cx={x + s(a.f / 30 + k) * 8} cy={24} rx={74} ry={22} fill="#475569" stroke={LINHA} strokeWidth={3} />)}
      {/* Tifão: cabeças de serpente por trás do vulcão */}
      {[-58, -30, 0, 30, 58].map((d, k) => { const h = (1 - preso) * (94 - Math.abs(d) * 0.4) + (a.mal ? a.q * 40 : 0), x = b.x + d * 1.1 + s(a.f / 8 + k) * 8, y = 196 - h; return <g key={d}><path d={`M${b.x + d * 0.6},${CHAO} Q${b.x + d * 1.5},${y + 50} ${x},${y}`} fill="none" stroke={LINHA} strokeWidth={17} /><path d={`M${b.x + d * 0.6},${CHAO} Q${b.x + d * 1.5},${y + 50} ${x},${y}`} fill="none" stroke="#16a34a" strokeWidth={11} /><ellipse cx={x} cy={y} rx={14} ry={10} fill="#22c55e" {...C} strokeWidth={2.6} /><circle cx={x - 5} cy={y - 3} r={2.6} fill="#fde047" /><path d={`M${x - 13},${y + 2} l-10,${s(a.f / 2 + k) * 3}`} stroke="#ef4444" strokeWidth={2.5} /></g>; })}
      <path d={`M232,${CHAO} L288,${CHAO - 62 - preso * 26} H356 L416,${CHAO} Z`} fill="#57534e" {...C} /><path d={`M288,${CHAO - 62 - preso * 26} H356 L344,${CHAO - 46 - preso * 26} L322,${CHAO - 54 - preso * 26} L302,${CHAO - 42 - preso * 26} Z`} fill="#f97316" {...C} strokeWidth={2} />
      {a.eu({ x: 92, maoD: raio ? { x: 152, y: 142 } : { x: 112, y: 92 + s(a.f / 6) * 3 }, maoE: { x: 60, y: 196 }, olhar: b, olhos: "foco", boca: raio ? 0.7 : 0.1 }, raio ? null : <g transform="translate(114 82) rotate(24)"><polygon points="-4,-34 10,-34 2,-10 12,-10 -8,26 -2,-2 -12,-2" fill="#fde047" {...C} strokeWidth={2.4} /></g>)}
      {raio ? <g><polyline points={`156,138 204,${118 + s(a.f * 2) * 10} 226,150 268,${128 + s(a.f * 3) * 10} ${b.x},${b.y}`} fill="none" stroke="#fff" strokeWidth={11} strokeLinejoin="round" opacity={0.7} /><polyline points={`156,138 204,${118 + s(a.f * 2) * 10} 226,150 268,${128 + s(a.f * 3) * 10} ${b.x},${b.y}`} fill="none" stroke="#fde047" strokeWidth={5} strokeLinejoin="round" /></g> : null}
    </g>
  );
};

// ---------------------------------------------------------------- Investigador é Teseu: o fio de Ariadne até o centro do labirinto
const FIO: Pt[] = [[212, 256], [212, 60], [404, 60], [404, 244], [240, 244], [240, 88], [376, 88], [376, 216], [268, 216], [268, 116], [348, 116], [348, 188], [308, 188], [308, 152]].map(([x, y]) => ({ x: x!, y: y! }));
const TAM = FIO.slice(1).map((p, k) => Math.hypot(p.x - FIO[k]!.x, p.y - FIO[k]!.y)), TOTAL = TAM.reduce((m, x) => m + x, 0);
const noFio = (q: number): Pt => { let d = q * TOTAL; for (let k = 0; k < TAM.length; k++) { if (d <= TAM[k]!) { const t = d / TAM[k]!; return { x: lerp(FIO[k]!.x, FIO[k + 1]!.x, t), y: lerp(FIO[k]!.y, FIO[k + 1]!.y, t) }; } d -= TAM[k]!; } return FIO[FIO.length - 1]!; };
const teseu = (a: Ato) => {
  const v = a.mal ? 1 - Math.exp(-a.n / 6) : cresce(a, 6), p = noFio(v), d = `M${FIO.map((q) => `${q.x},${q.y}`).join(" L")}`;
  return (
    <g>
      <Fundo ceu="#e7d8b5" chao="#b08d57" /><rect x={196} y={44} width={224} height={CHAO - 44} rx={4} fill="#78716c" {...C} strokeWidth={4} />
      <path d={d} fill="none" stroke="#f5efe0" strokeWidth={20} strokeLinejoin="round" strokeLinecap="square" />
      <path d={d} fill="none" stroke="#dc2626" strokeWidth={3.6} strokeLinejoin="round" strokeDasharray={`${v * TOTAL} ${TOTAL}`} />
      {/* Minotauro no centro */}
      <g transform={`translate(308 ${a.ok ? 152 + a.q * 8 : 150}) rotate(${a.ok ? a.q * 90 : a.mal ? s(a.f * 1.5) * 8 : 0}) scale(${a.mal ? 1 + a.q * 0.5 : 1})`}><path d="M-13,-8 Q-24,-12 -20,-24 M13,-8 Q24,-12 20,-24" fill="none" stroke={LINHA} strokeWidth={8} /><path d="M-13,-8 Q-24,-12 -20,-24 M13,-8 Q24,-12 20,-24" fill="none" stroke="#fef3c7" strokeWidth={4} /><path d="M-14,-12 H14 L9,14 H-9 Z" fill="#7c2d12" {...C} strokeWidth={2.4} /><circle cx={-5} cy={-4} r={2.4} fill="#fde047" /><circle cx={5} cy={-4} r={2.4} fill="#fde047" /><ellipse cy={9} rx={6} ry={4} fill="#fda4af" stroke={LINHA} strokeWidth={1.6} /></g>
      {/* a tocha dele andando no labirinto */}
      <circle cx={p.x} cy={p.y} r={20 + s(a.f / 4) * 2} fill="#fbbf24" opacity={0.35} /><circle cx={p.x} cy={p.y} r={8} fill={OURO} {...C} strokeWidth={2.6} /><g transform={`translate(${p.x} ${p.y - 4})`}><Chamas f={a.f} s={0.22} /></g>
      <path d={`M132,196 Q170,${216 + s(a.f / 9) * 6} 212,256`} fill="none" stroke="#dc2626" strokeWidth={3} />
      {a.eu({ x: 86, maoD: { x: 130, y: 190 }, maoE: { x: 112, y: 206 }, olhar: p, olhos: a.mal ? "susto" : "foco" }, <g transform={`translate(130 188) rotate(${a.n * 160})`}><circle r={Math.max(7, 16 - v * 8)} fill="#dc2626" {...C} /><path d="M-8,-4 Q0,4 8,-4 M-8,4 Q0,-4 8,4" fill="none" stroke="#7f1d1d" strokeWidth={2} /></g>)}
    </g>
  );
};

// ---------------------------------------------------------------- Falador é Orfeu: a música atrai os bichos, um a um
const PLATEIA = ["phi4:14b", "llama3:8b", "mistral:7b", "qwen2.5:7b", "smollm:1b", "gemma:7b"];
const orfeu = (a: Ato) => {
  const q = a.prep ? 0 : a.ok ? PLATEIA.length : Math.min(PLATEIA.length, a.n / 2), m = { x: 122, y: 172 };
  return (
    <g>
      <Fundo ceu="#bbf7d0" chao="#4d7c0f" />
      {[20, 390].map((x, k) => <g key={x} transform={`rotate(${s(a.f / 12 + k) * (a.prep ? 1 : 4)} ${x} ${CHAO})`}><rect x={x - 7} y={150} width={14} height={CHAO - 150} fill="#7a4a20" {...C} /><circle cx={x} cy={126} r={40} fill="#16a34a" {...C} /></g>)}
      {PLATEIA.map((mod, k) => { const u = lim(q - k), foge = a.mal ? a.q : 0, x = lerp(470, 206 + k * 40, u) + foge * 260, i = k % 2 ? 6 : -6; if (u <= 0) return null; const B = montarBicho({ p: perfil(mod), f: a.f + k * 11, x: 0, chao: 0, maoD: { x: 40, y: -60 + s(a.f / 5 + k) * 12 }, maoE: { x: -40, y: -60 - s(a.f / 5 + k) * 12 }, olhar: { x: -300, y: -120 }, olhos: u >= 1 && !a.mal ? "fechados" : "abertos", boca: 0.1, pulo: u < 1 ? -Math.abs(s(a.f / 3)) * 14 : 0 });
        return <g key={mod} transform={`translate(${x} ${CHAO + i}) rotate(${u >= 1 ? s(a.f / 9 + k) * 4 : 0}) scale(0.42)`}>{B.costas}{B.corpo}{B.frente}</g>; })}
      {a.eu({ x: 84, maoD: { x: m.x + 14, y: m.y + s(a.f / 2) * (a.prep ? 1 : 9) }, maoE: { x: m.x - 22, y: m.y + 4 }, olhar: { x: 300, y: 200 }, olhos: a.prep ? "foco" : "fechados", boca: a.prep ? 0 : 0.3 + Math.abs(s(a.f / 6)) * 0.4 }, (
        <g transform={`translate(${m.x} ${m.y})`}><path d="M-18,-30 Q-27,8 -8,20 H8 Q27,8 18,-30" fill="none" stroke={LINHA} strokeWidth={10} strokeLinecap="round" /><path d="M-18,-30 Q-27,8 -8,20 H8 Q27,8 18,-30" fill="none" stroke={OURO} strokeWidth={5} strokeLinecap="round" /><line x1={-21} x2={21} y1={-24} y2={-24} stroke="#8a5a10" strokeWidth={5} />{[-7, 0, 7].map((x) => <line key={x} x1={x} x2={x * 0.9} y1={-22} y2={18} stroke="#fff3c4" strokeWidth={1.6} />)}</g>))}
      {a.prep || a.mal ? null : [0, 1, 2, 3, 4].map((k) => { const z = ((a.f * 1.6 + k * 40) % 200) / 200; return <text key={k} x={140 + z * 230} y={140 - s(z * 6 + k) * 22 - z * 30} fontSize={24} fontWeight={900} fill={["#7c3aed", "#dc2626", "#0369a1"][k % 3]} opacity={s(z * Math.PI)}>{k % 2 ? "♫" : "♪"}</text>; })}
    </g>
  );
};

// ---------------------------------------------------------------- os outros semideuses são Héracles: cabeça a cabeça, vence a Hidra
const heracles = (a: Ato) => {
  const N = 9, t = a.n % 1, mortas = a.prep ? 0 : a.mal ? Math.round((Math.floor(a.n) % N) * (1 - a.q)) : a.ok ? Math.max(Math.floor(a.n) % N, Math.round(a.q * N)) : Math.floor(a.n) % N, golpe = !a.prep && !a.ok && t > 0.7 ? (t - 0.7) / 0.3 : 0, ang = lerp(-40, 70, golpe);
  const h = { x: lerp(122, 168, golpe), y: lerp(112, 168, golpe) };
  return (
    <g>
      <Fundo ceu="#a7f3d0" chao="#365314" /><ellipse cx={320} cy={CHAO} rx={104} ry={14} fill="#0e7490" opacity={0.7} />
      {Array.from({ length: N }, (_, k) => { const u = k / (N - 1) - 0.5, viva = k >= mortas, x = 318 + u * 190 + s(a.f / 9 + k) * 6, y = 112 - Math.cos(u * 3) * 36 + s(a.f / 7 + k * 2) * 5, fim = viva ? { x, y } : { x: 318 + u * 110, y: 190 }; const d = `M318,${CHAO - 26} Q${318 + u * 70},190 ${fim.x},${fim.y}`; return (
        <g key={k}><path d={d} fill="none" stroke={LINHA} strokeWidth={17} strokeLinecap="round" /><path d={d} fill="none" stroke={viva ? "#15803d" : "#57534e"} strokeWidth={11} strokeLinecap="round" />
          {viva ? <g transform={`translate(${x} ${y})`}><path d="M10,-11 Q-14,-15 -22,-2 L-6,3 L-20,9 Q-4,16 10,10 Z" fill="#22c55e" {...C} strokeWidth={2.6} /><circle cx={-3} cy={-6} r={3} fill="#fde047" stroke={LINHA} strokeWidth={1.4} /></g> : <circle cx={fim.x} cy={fim.y} r={7} fill="#f97316" opacity={0.7 + 0.3 * s(a.f / 4 + k)} stroke={LINHA} strokeWidth={2} />}</g>); })}
      <ellipse cx={318} cy={CHAO - 22} rx={58} ry={30} fill={mortas >= N ? "#57534e" : "#15803d"} {...C} strokeWidth={4} />
      {a.eu({ x: 88, maoD: a.ok ? { x: 112, y: 70 } : h, maoE: { x: 62, y: 198 }, olhar: { x: 300, y: 120 }, olhos: a.mal ? "susto" : "foco", boca: golpe ? 0.7 : 0 }, (
        <g transform={`translate(${a.ok ? 112 : h.x} ${a.ok ? 70 : h.y}) rotate(${a.ok ? 0 : ang})`}><path d="M-4,8 L-13,-52 Q0,-68 13,-52 L4,8 Z" fill="#92400e" {...C} />{[[-5, -46], [5, -38], [-3, -28]].map(([x, y]) => <circle key={y} cx={x} cy={y} r={2.6} fill="#fde68a" stroke={LINHA} strokeWidth={1.2} />)}</g>))}
    </g>
  );
};

type Cena = { desenha: (a: Ato) => React.ReactNode; /** o que é, para quem passa o mouse */ nome: string };
export const FACANHAS: Record<string, Cena> = {
  odisseu: { desenha: odisseu, nome: "a flecha pelos doze machados" },
  atlas: { desenha: atlas, nome: "sustentando o céu" },
  socrates: { desenha: socrates, nome: "fazendo a ideia nascer com perguntas" },
  hermes: { desenha: hermes, nome: "levando as mensagens dos deuses" },
  hestia: { desenha: hestia, nome: "alimentando o fogo sagrado" },
  egide: { desenha: egide, nome: "virando flechas em pedra com a Medusa" },
  argos: { desenha: argos, nome: "vigiando Io com cem olhos" },
  mnemosine: { desenha: mnemosine, nome: "enchendo as ânforas das nove Musas" },
  nemesis: { desenha: nemesis, nome: "pesando cada ato na balança" },
  arquimedes: { desenha: arquimedes, nome: "erguendo o mundo com a alavanca" },
  demeter: { desenha: demeter, nome: "fazendo o trigal crescer" },
  prometeu: { desenha: prometeu, nome: "moldando o homem no barro" },
  olimpo: { desenha: olimpo, nome: "prendendo Tifão debaixo do Etna" },
  "app:investigador": { desenha: teseu, nome: "no labirinto com o fio de Ariadne" },
  "app:falador": { desenha: orfeu, nome: "encantando os bichos com a lira" },
};
const HERACLES: Cena = { desenha: heracles, nome: "enfrentando a Hidra" };
export const facanhaDe = (id: string): Cena => FACANHAS[id] ?? HERACLES;

/** A cena da oficina. `fim`: quadros desde que a tarefa acabou (ausente = ainda trabalhando). */
export const Facanha: React.FC<{ agente: string; model: string; armas?: Record<string, ArmaReal>; f: number; vivo?: Vivo; fim?: { ok: boolean; t: number } }> = ({ agente, model, armas, f, vivo, fim }) => {
  const c = facanhaDe(agente), n = passosDe(vivo), q = fim ? lim(fim.t / 24) : 0;
  const eu = (o: Eu, obj?: React.ReactNode) => { const B = montarAgente({ id: agente, model, mapa: armas, f, chao: CHAO, ...o }); return <g>{B.costas}{B.corpo}{obj}{B.frente}</g>; };
  const a: Ato = { f, n, prep: n <= 0 && !fim, ok: fim?.ok === true, mal: fim?.ok === false, q, eu };
  const texto = (vivo?.tail || vivo?.entradas?.join(" · ") || "").replace(/\s+/g, " ").trim().slice(-50);
  return (
    <g>
      <title>{c.nome}</title>
      {/* um pouco menor que a janela: as cortinas presas cobrem ~30 de cada lado */}
      <g transform={`translate(${CENA_W / 2} ${CENA_H - 24}) scale(0.87) translate(${-CENA_W / 2} ${-CHAO - 2})`}>{c.desenha(a)}</g>
      {/* o que o modelo está escrevendo agora, de verdade */}
      <rect y={CENA_H - 24} width={CENA_W} height={24} fill="#1b1526" /><text x={CENA_W - 38} y={CENA_H - 8} textAnchor="end" fontFamily={MONO} fontSize={12} fill="#d9f99d">{fim ? (fim.ok ? "terminou" : "falhou") : texto ? `${texto}${f % 20 < 10 ? "▌" : " "}` : "preparando…"}</text>
    </g>
  );
};
