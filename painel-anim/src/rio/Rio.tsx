import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { LINHA } from "../mito/Palco";
import { Rosto } from "../mito/oficios/rostos";

export type Dados = { epicos: number; cards: number; a_fazer: number; dev: number; feitos: number; qa: number; prod: number; recusadas: number; refinados: number; com_erro: number; ambientes?: Record<string, { ligado: boolean; proximo?: number; usos: Record<string, number> }> };
export const W = 960, H = 590;
export type Evento = { id: string; quando: number; card: string; de: string; para: string; quem: string; ini?: number };
// uma viagem: embarca em Ítaca, anda porto a porto deixando cada card na sua ilha, e volta
export const PERNA = 60, VOLTA = 90, EMBARQUE = 45, CABEM = 8;
export const DURA = EMBARQUE + 6 * PERNA + VOLTA;
export type Viagem = { ini: number; passageiros: Evento[] };
const Placa: React.FC<{ x: number; y: number; nome: string; v: number; cor: string; entra: number; sufixo?: string }> = ({ x, y, nome, v, cor, entra, sufixo }) => {
  const f = useCurrentFrame(), { fps } = useVideoConfig();
  const s = spring({ frame: f - entra, fps, config: { damping: 14 } });
  const n = Math.round(interpolate(f, [entra, entra + 45], [0, v], { ...preso, easing: Easing.out(Easing.cubic) }));
  return (
    <g transform={`translate(${x},${y + (1 - s) * 12})`} opacity={Math.min(1, s)}>
      <rect x={-6} y={-30} width={134} height={48} rx={10} fill="#0b1224" opacity={0.85} stroke={cor} strokeWidth={1.5} />
      <text x={6} y={-13} fill="#cbd5e1" fontSize={10.5} letterSpacing={0.5}>{nome.toUpperCase()}</text>
      <text x={6} y={10} fill="#f8fafc" fontSize={21} fontWeight={700}>{n.toLocaleString("pt-BR")}{sufixo ? <tspan fontSize={11} fontWeight={400} fill="#94a3b8"> {sufixo}</tspan> : null}</text>
    </g>
  );
};

const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
type P = [number, number];
const L = { stroke: LINHA, strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;

// a vida de um card (o soldado), na ordem em que o Felipe contou
const PORTOS: { nome: string; x: number; y: number }[] = [
  { nome: "Ítaca", x: 70, y: 300 },
  { nome: "Troia", x: 208, y: 185 },
  { nome: "Polifemo", x: 346, y: 310 },
  { nome: "Circe", x: 484, y: 185 },
  { nome: "Trinácia", x: 622, y: 310 },
  { nome: "Sereias", x: 758, y: 185 },
  { nome: "Volta a Ítaca", x: 890, y: 300 },
];
const PARADA: Record<string, number> = { itaca: 0, troia: 1, polifemo: 2, circe: 3, trinacia: 4, casa: 6 };
const NOME: Record<string, string> = { itaca: "Ítaca", troia: "Troia", polifemo: "Polifemo", circe: "Circe", trinacia: "Trinácia", casa: "Ítaca" };

// ponto da rota entre dois portos (curva suave)
const trecho = (i: number, t: number): P => {
  const a = PORTOS[i], b = PORTOS[i + 1], s = t * t * (3 - 2 * t);
  return [a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * s + 52];
};
const linha = (i: number) => "M" + Array.from({ length: 25 }, (_, k) => trecho(i, k / 24).join(",")).join(" L");
// posição contínua na rota: 2.5 é o meio do caminho entre o porto 2 e o 3
const naRota = (v: number): P => { const i = Math.min(PORTOS.length - 2, Math.max(0, Math.floor(v))); return trecho(i, Math.min(1, v - i)); };

const Ilha: React.FC<{ x: number; y: number; children: React.ReactNode }> = ({ x, y, children }) => (
  <g transform={`translate(${x},${y}) scale(0.86)`}>
    <path d="M-72,14 C-66,-14 -30,-22 0,-20 C40,-24 70,-8 74,14 C40,30 -40,30 -72,14 Z" fill="#c9a86a" {...L} />
    <path d="M-52,6 C-36,-16 30,-20 54,4 C20,14 -20,14 -52,6 Z" fill="#4d7c46" />
    {children}
  </g>
);

const casa = (
  <g>
    <path d="M-44,-4 V-32 L-22,-50 L0,-32 V-4 Z" fill="#fef3c7" {...L} />
    <path d="M-48,-30 L-22,-54 L4,-30" fill="none" stroke="#c2410c" strokeWidth={7} strokeLinecap="round" />
    <rect x={-28} y={-22} width={12} height={18} fill="#7c4a21" {...L} />
    <path d="M30,-4 V-24" stroke="#7c4a21" strokeWidth={7} />
    <circle cx={30} cy={-38} r={19} fill="#84a95b" {...L} />
  </g>
);

const Porco: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g transform={`translate(${x},${y})`}>
    <ellipse rx={11} ry={8} fill="#f9a8d4" {...L} strokeWidth={2} />
    <circle cx={9} cy={-3} r={5.5} fill="#f9a8d4" {...L} strokeWidth={2} />
    <ellipse cx={13} cy={-2} rx={2.8} ry={2.2} fill="#f472b6" />
    <path d="M6,-7 L5,-13 L11,-9 Z" fill="#f472b6" />
    <path d="M-5,7 V11 M4,7 V11" {...L} />
  </g>
);

const cenas = (f: number): React.ReactNode[] => [
  <g key="itaca">{casa}</g>,
  // Troia: onde o Odisseu melhora o soldado
  <g key="troia">
    <path d="M-50,-4 V-40 h12 v8 h10 v-8 h12 v8 h10 v-8 h12 V-4 Z" fill="#d6c3a0" {...L} />
    <path d="M16,-2 V-20 h26 l6,-22 l14,6 l-6,6 l-4,30 h-8 v-14 h-14 v14 Z" fill="#8a5a2b" {...L} />
  </g>,
  // Polifemo: o ciclope, a luta do desenvolvimento
  <g key="polifemo" transform={`translate(0,${Math.sin(f / 12) * 2})`}>
    <path d="M-30,-2 C-34,-34 34,-34 30,-2 Z" fill="#a8785a" {...L} />
    <circle cy={-44} r={22} fill="#c49a7a" {...L} />
    <circle cy={-48} r={8} fill="#fff" {...L} strokeWidth={2} />
    <circle cx={Math.sin(f / 15) * 3} cy={-48} r={3.5} fill={LINHA} />
    <path d="M-10,-32 Q0,-26 10,-32" fill="none" {...L} />
  </g>,
  // Circe: quem chega com erro vira porco e fica até ser corrigido
  <g key="circe">
    <path d="M-40,-36 L0,-60 L40,-36 Z" fill="#c4b5fd" {...L} />
    {[-30, -10, 10, 30].map((x) => <rect key={x} x={x - 4} y={-36} width={8} height={32} fill="#ede9fe" {...L} />)}
    {[0, 1, 2].map((k) => <circle key={k} cx={48 + Math.sin(f / 11 + k * 2) * 6} cy={-20 - ((f * 0.5 + k * 18) % 54)} r={4} fill="#c084fc" opacity={0.7} />)}
  </g>,
  // o gado sagrado: o teste que não se pode matar (QA)
  <g key="gado">
    {[-30, 26].map((x, k) => (
      <g key={x} transform={`translate(${x},${-20 - k * 4 + Math.sin(f / 18 + k * 3) * 1.5})`}>
        <path d="M-12,8 V18 M10,8 V18" {...L} />
        <ellipse rx={19} ry={11} fill="#fff7e6" {...L} />
        <circle cx={-6} cy={-2} r={5} fill="#b45309" />
        <circle cx={19} cy={-8} r={9} fill="#fff7e6" {...L} />
        <path d="M14,-16 Q10,-24 15,-25 M24,-16 Q30,-23 25,-26" fill="none" stroke="#fbbf24" strokeWidth={3} strokeLinecap="round" />
        <circle cx={22} cy={-9} r={1.8} fill={LINHA} />
      </g>
    ))}
    <circle cy={-60} r={11} fill="#fbbf24" opacity={0.85 + 0.15 * Math.sin(f / 8)} />
  </g>,
  // Sereias: a última passagem antes de casa
  <g key="sereias">
    <path d="M-40,-2 L-22,-30 L4,-20 L30,-34 L46,-2 Z" fill="#64748b" {...L} />
    <circle cx={-20} cy={-44} r={10} fill="#e8b48a" {...L} strokeWidth={2} />
    <path d="M-31,-44 C-34,-60 -6,-60 -9,-44 C-14,-52 -26,-52 -31,-44 Z" fill="#c2410c" />
    <path d="M-26,-34 C-30,-20 -16,-18 -6,-22 L4,-28 L2,-14 L-8,-20 C-20,-10 -10,-28 -14,-34 Z" fill="#2dd4bf" {...L} strokeWidth={2} />
    {[0, 1].map((k) => <text key={k} x={14 + k * 18 + Math.sin(f / 10 + k) * 4} y={-40 - ((f * 0.6 + k * 24) % 40)} fill="#fde047" fontSize={20}>♪</text>)}
  </g>,
  <g key="volta">{casa}</g>,
];

const Soldado: React.FC<{ x: number; y: number; ouro?: boolean }> = ({ x, y, ouro }) => (
  <g transform={`translate(${x},${y})`}>
    <circle r={6.5} fill="#e8b48a" {...L} strokeWidth={2} />
    <path d="M-7,-1 C-7,-11 7,-11 7,-1 Z" fill={ouro ? "#fbbf24" : "#94a3b8"} {...L} strokeWidth={2} />
    {ouro ? <path d="M-5,-9 C-2,-17 7,-16 8,-8" fill="none" stroke="#ef4444" strokeWidth={3.5} strokeLinecap="round" /> : null}
  </g>
);
const banco = (k: number): P => [(k % 2 ? 6 : -40) + Math.floor(k / 4) * 11 + (k % 2 ? 0 : (k % 4) * 3), k % 2 ? -16 : -13];
const destino = (e: Evento) => PARADA[e.para] ?? 0;
// onde o barco está na rota (0 = Ítaca, 6 = Ítaca da chegada) num quadro da viagem
const posicao = (q: number) => {
  if (q < EMBARQUE) return 0;
  const ida = q - EMBARQUE;
  if (ida < 6 * PERNA) return Math.floor(ida / PERNA) + Easing.inOut(Easing.sin)(Math.min(1, (ida % PERNA) / (PERNA - 15)));
  return interpolate(ida - 6 * PERNA, [15, VOLTA], [6, 0], { ...preso, easing: Easing.inOut(Easing.sin) });
};
// chegou na ilha dele quando o barco passa por lá
const chegou = (q: number, e: Evento) => q >= EMBARQUE + destino(e) * PERNA - 10;

const Passageiro: React.FC<{ e: Evento; x: number; y: number }> = ({ e, x, y }) => (e.para === "circe" ? <Porco x={x} y={y} /> : <Soldado x={x} y={y} ouro={destino(e) >= 1} />);

const Frota: React.FC<{ viagem?: Viagem; antes: Evento[]; cais: number }> = ({ viagem, antes, cais }) => {
  const f = useCurrentFrame();
  const q = viagem ? Math.min(DURA, Math.max(0, f - viagem.ini)) : 0;
  const vao = viagem?.passageiros ?? [];
  const [x, y] = naRota(posicao(q));
  const a_bordo = vao.filter((e) => !chegou(q, e));
  // em cada ilha: quem desembarcou nesta viagem e quem já estava (vale a última parada de cada card)
  const onde = new Map<string, Evento>();
  [...antes, ...vao.filter((e) => chegou(q, e))].forEach((e) => onde.set(e.card, e));
  return (
    <g>
      {PORTOS.map((porto, i) => {
        const aqui = [...onde.values()].filter((e) => destino(e) === i);
        return (
          <g key={porto.nome}>
            {aqui.slice(-8).map((e, k) => <Passageiro key={e.card} e={e} x={porto.x - 33 + (k % 4) * 22} y={porto.y + 2 + Math.floor(k / 4) * 12} />)}
          </g>
        );
      })}
      {cais > 0 ? <text x={PORTOS[0].x} y={PORTOS[0].y + 40} textAnchor="middle" fill="#fde047" fontSize={12} fontWeight={700}>{cais} no cais, esperando o barco</text> : null}
      <g transform={`translate(${x},${y + Math.sin(f / 9) * 3}) rotate(${Math.sin(f / 13) * 3})`}>
        <path d="M0,-6 V-74" stroke="#7c4a21" strokeWidth={5} strokeLinecap="round" />
        <path d={`M3,-72 C${34 + Math.sin(f / 7) * 5},-62 ${34 + Math.sin(f / 7) * 5},-40 3,-28 Z`} fill="#fef3c7" {...L} />
        <g transform="translate(-16,-30) scale(0.34)"><Rosto id="odisseu" f={f} clip="rio-od" /></g>
        <path d="M-44,-12 C-34,14 34,14 46,-14 L52,-26 L36,-12 L-36,-10 L-50,-24 Z" fill="#9a5b2e" {...L} />
        {a_bordo.map((e, k) => <Soldado key={e.id} x={banco(k)[0]} y={banco(k)[1]} ouro={posicao(q) >= 1} />)}
      </g>
    </g>
  );
};

// o diário de bordo: quem está nesta viagem, pela linha de log
const Diario: React.FC<{ viagem?: Viagem }> = ({ viagem }) => {
  const linhas = [...(viagem?.passageiros ?? [])].reverse();
  return (
    <g transform="translate(16,520)">
      {linhas.length === 0 ? <text fill="#94a3b8" fontSize={13}>O barco está em Ítaca, esperando o primeiro log.</text> : null}
      {linhas.map((e, k) => (
        <text key={e.id} x={(k >> 2) * 474} y={(k % 4) * 18} fontSize={12} fill="#cbd5e1" fontFamily="ui-monospace, monospace">
          {hora(e.quando)} {e.card.replace(/^.*\//, "")} {NOME[e.de]}→{NOME[e.para]} · {e.quem.slice(0, 18)}
        </text>
      ))}
    </g>
  );
};

// o portão do Limentino: sobe quando o ambiente está no ar
const hora = (s: number) => new Date(s * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
// cronômetro: 1:05:09 ou 24:59
const relogio = (s: number) => {
  const t = Math.max(0, Math.round(s)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), dois = (v: number) => String(v).padStart(2, "0");
  return h ? `${h}:${dois(m)}:${dois(t % 60)}` : `${dois(m)}:${dois(t % 60)}`;
};
const Portao: React.FC<{ x: number; y: number; nome: string; quando: string; a?: { ligado: boolean; proximo?: number; usos: Record<string, number> } }> = ({ x, y, nome, quando, a }) => {
  const f = useCurrentFrame();
  const agora = Date.now() / 1000, fecha = Math.max(0, ...Object.values(a?.usos ?? {})) - agora;
  const aberto = !!a?.ligado, cor = aberto ? "#4ade80" : "#f87171";
  const grade = aberto ? interpolate(f, [30, 60], [0, -24], preso) : 0;
  return (
    <g transform={`translate(${x},${y})`}>
      <path d="M-20,20 V-14 Q0,-34 20,-14 V20" fill="#0b1224" stroke="#d6c3a0" strokeWidth={6} />
      <g transform={`translate(0,${grade})`} opacity={aberto ? 0.35 : 1}>
        {[-10, 0, 10].map((gx) => <path key={gx} d={`M${gx},-12 V18`} stroke="#94a3b8" strokeWidth={3} />)}
      </g>
      <circle cy={-34} r={5} fill={cor} opacity={aberto ? 0.7 + 0.3 * Math.sin(f / 6) : 1} />
      <text y={36} textAnchor="middle" fill={cor} fontSize={11} fontWeight={700}>{nome} {aberto ? "aberto" : "fechado"}{!aberto && a?.proximo ? ` · abre ${hora(a.proximo)}` : ""}</text>
      <text y={66} textAnchor="middle" fill={cor} fontSize={17} fontWeight={700} fontFamily="ui-monospace, monospace">{aberto ? (fecha > 0 ? `⏱ ${relogio(fecha)}` : "") : a?.proximo ? (a.proximo > agora ? `⏱ ${relogio(a.proximo - agora)}` : "⏱ na fila") : ""}</text>
      <text y={50} textAnchor="middle" fill="#cbd5e1" fontSize={10}>{quando} · fica 30 min</text>
    </g>
  );
};

export const Rio: React.FC<{ d: Dados; viagem?: Viagem; antes?: Evento[]; cais?: number }> = ({ d, viagem, antes = [], cais = 0 }) => {
  const f = useCurrentFrame();
  const larg = (v: number) => Math.max(6, (40 * v) / (d.cards || 1));
  // a corrente entre os portos tem a largura do que passa por ela
  const correntes = [d.cards, d.refinados, d.dev + d.feitos, d.feitos, d.feitos, d.feitos].map(larg);
  const placas: [number, number, string, number, string, string?][] = [
    [12, 466, "Ítaca · Nascidos", d.cards, "#fbbf24", "cards"],
    [160, 60, "Troia · Refinados", d.refinados, "#38bdf8"],
    [276, 466, "Polifemo · Em dev", d.dev, "#fb923c"],
    [414, 60, "Circe · Com erro", d.com_erro, "#c084fc"],
    [552, 466, "Trinácia · QA", d.qa, "#fde047", "entregas"],
    [688, 60, "Sereias · Passaram", d.prod, "#2dd4bf", "entregas"],
    [802, 466, "Ítaca · Concluídos", d.feitos, "#34d399", "cards"],
  ];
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
        <Portao x={430} y={352} nome="DEV" quando="de 1 em 1 h" a={d.ambientes?.dev} />
        <Portao x={712} y={352} nome="QA" quando="de 2 em 2 h" a={d.ambientes?.qa} />
        <Frota viagem={viagem} antes={antes} cais={cais} />
        <Diario viagem={viagem} />
        <Placa x={12} y={60} nome="Épicos" v={d.epicos} cor="#fbbf24" entra={4} />
        {placas.map(([x, y, nome, v, cor, sufixo], k) => <Placa key={nome} x={x} y={y} nome={nome} v={v} cor={cor} sufixo={sufixo} entra={10 + k * 10} />)}
      </svg>
    </AbsoluteFill>
  );
};
