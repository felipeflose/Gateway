import React from "react";
import { CenaPolifemo, JANELA, MOMENTOS } from "./Polifemo";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { LINHA } from "../mito/Palco";
import { Rosto } from "../mito/oficios/rostos";

export type Dados = { epicos: number; cards: number; a_fazer: number; dev: number; feitos: number; qa: number; prod: number; recusadas: number; refinados: number; com_erro: number; ambientes?: Record<string, { ligado: boolean; proximo?: number; usos: Record<string, number> }> };
export const W = 960, H = 660;
export type Evento = { id: string; quando: number; card: string; de: string; para: string; quem: string; ini?: number };
// uma viagem: embarca em Ítaca, anda porto a porto deixando cada card na sua ilha, e volta
export const PERNA = 60, VOLTA = 90, EMBARQUE = 45, CABEM = 200, DESENHADOS = 12;
export const DURA = EMBARQUE + 6 * PERNA + VOLTA;       // VOLTA: descanso em Ítaca antes de zarpar de novo
export type Viagem = { ini: number; passageiros: Evento[] };
export type Nascido = { id: string; chegou: number; de: string; para: string };
// fora da rota do barco: quem acabou (Elísios), quem está encurralado (Cila e Caríbdis) e quem não tem solução (Hades)
export const LIMBOS: Record<string, { nome: string; x: number; y: number; cor: string; conta: string }> = {
  elisios: { nome: "Campos Elísios", x: 225, y: 140, cor: "#fde68a", conta: "descansando" },
  cila: { nome: "Cila e Caríbdis", x: 345, y: 522, cor: "#fda4af", conta: "encurralados" },
  hades: { nome: "Hades", x: 72, y: 508, cor: "#cbd5e1", conta: "sem solução" },
};
const BERCO = 30 * 120;                                  // por 2 min o recém-nascido fica em destaque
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
// um mapa estilizado: Ítaca a oeste, Troia na costa da Ásia, e o resto do mar de volta para casa
const PORTOS = [
  { nome: "Ítaca", x: 190, y: 290 }, { nome: "Troia", x: 800, y: 130 }, { nome: "Polifemo", x: 810, y: 320 },
  { nome: "Circe", x: 700, y: 475 }, { nome: "Trinácia", x: 475, y: 535 }, { nome: "Sereias", x: 220, y: 500 },
];
const PARADA: Record<string, number> = { itaca: 0, troia: 1, polifemo: 2, circe: 3, trinacia: 4, casa: 6 };
const NOME: Record<string, string> = { itaca: "Ítaca", troia: "Troia", polifemo: "Polifemo", circe: "Circe", trinacia: "Trinácia", casa: "Ítaca" };

// o caminho de cada perna, pelo mar (o barco atraca logo abaixo da ilha)
const cais_ = (i: number): P => (i % 6 === 0 ? [PORTOS[0].x + 52, PORTOS[0].y + 92] : [PORTOS[i].x, PORTOS[i].y + 46]);
const PERNAS: P[][] = [
  [cais_(0), [255, 410], [420, 462], [575, 395], [665, 262], cais_(1)],
  [cais_(1), [712, 262], cais_(2)],
  [cais_(2), [800, 455], cais_(3)],
  [cais_(3), [590, 535], cais_(4)],
  [cais_(4), [345, 590], cais_(5)],
  [cais_(5), [110, 455], cais_(0)],
];
// curva suave que passa por todos os pontos da perna (Catmull-Rom)
const curva = (pts: P[], t: number): P => {
  const n = pts.length - 1, k = Math.min(n - 1, Math.floor(t * n)), u = t * n - k;
  const [a, b, c, d] = [pts[Math.max(0, k - 1)], pts[k], pts[k + 1], pts[Math.min(n, k + 2)]];
  return [0, 1].map((j) => 0.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u * u * u)) as P;
};
// 2.5 é o meio da terceira perna
const naRota = (v: number): P => { const i = Math.min(5, Math.max(0, Math.floor(v))); return curva(PERNAS[i], Math.min(1, v - i)); };
const linha = (i: number) => "M" + Array.from({ length: 41 }, (_, k) => curva(PERNAS[i], k / 40).join(",")).join(" L");

// as outras paradas da Odisseia: desenhadas e sem uso por enquanto
const RESERVA: [number, number, string, string][] = [
  [692, 132, "Cícones", "⚔"], [330, 625, "Lotófagos", "✿"], [62, 62, "Éolo", "≋"], [196, 70, "Lestrígones", "▲"],
  [592, 462, "Calipso", "♥"], [68, 325, "Feácios", "⛵"],
];

const TERRA = { fill: "#7a8f5a", stroke: "#d9c28f", strokeWidth: 5, strokeLinejoin: "round" } as const;
const Mapa: React.FC = () => (
  <g>
    <g opacity={0.55}>
      {/* a Grécia continental e o Peloponeso */}
      <path d="M268,0 L640,0 L622,48 L668,92 L612,112 L646,168 L598,188 L636,236 L574,246 L548,214 L520,238 L478,222 L494,262 L540,268 L528,306 L566,334 L520,348 L534,396 L494,376 L478,424 L450,374 L420,414 L398,356 L352,352 L372,306 L338,282 L392,258 L432,262 L420,236 L360,214 L318,226 L300,176 L338,150 L286,108 L306,62 Z" {...TERRA} />
      {/* a costa da Ásia */}
      <path d="M884,0 L960,0 L960,660 L912,590 L930,516 L872,470 L906,412 L862,372 L902,300 L856,262 L894,208 L846,176 L880,108 L852,66 Z" {...TERRA} />
    </g>
    <text x={452} y={96} textAnchor="middle" fill="#f5ecd3" opacity={0.7} fontSize={22} fontWeight={700} letterSpacing={8}>GRÉCIA</text>
    {RESERVA.map(([x, y, nome, marca]) => (
      <g key={nome} transform={`translate(${x},${y})`} opacity={0.75}>
        <ellipse rx={30} ry={12} fill="#c9a86a" {...L} strokeWidth={2} />
        <ellipse cy={-2} rx={20} ry={7} fill="#4d7c46" />
        <text y={-6} textAnchor="middle" fontSize={20} fill="#fef3c7">{marca}</text>
        <text y={27} textAnchor="middle" fontSize={11} fill="#cbd5e1">{nome}</text>
      </g>
    ))}
  </g>
);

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
  const ida = q - EMBARQUE;
  if (ida <= 0) return 0;
  if (ida >= 6 * PERNA) return 6;                     // deu a volta: está em Ítaca de novo
  return Math.floor(ida / PERNA) + Easing.inOut(Easing.sin)(Math.min(1, (ida % PERNA) / (PERNA - 15)));
};
// chegou na ilha dele quando o barco passa por lá
const chegou = (q: number, e: Evento) => q >= EMBARQUE + destino(e) * PERNA - 10;

// cronômetro: 1:05:09 ou 24:59
const relogio = (s: number) => {
  const t = Math.max(0, Math.round(s)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), dois = (v: number) => String(v).padStart(2, "0");
  return h ? `${h}:${dois(m)}:${dois(t % 60)}` : `${dois(m)}:${dois(t % 60)}`;
};
// o que o soldado faz em cada ilha (na ordem dos portos; nas Sereias ele só passa)
const FAZ = ["comemorando", "treinando com Odisseu", "codando na caverna", "no conserto", "testando o gado", ""];

const Trabalhador: React.FC<{ ilha: number; x: number; y: number; f: number }> = ({ ilha, x, y, f }) => {
  if (ilha === 3) {                                    // Circe: o porco fuça e anda até voltar a ser soldado
    return <g transform={`translate(${Math.sin(f / 14) * 7},0)`}><Porco x={x} y={y + Math.abs(Math.sin(f / 5)) * 2} />
      {Math.sin(f / 9) > 0.4 ? <text x={x + 8} y={y - 10} fontSize={11} fill="#e9d5ff">✦</text> : null}</g>;
  }
  const bate = Math.abs(Math.sin(f / 5)), braco = { stroke: "#e8b48a", strokeWidth: 3.5, strokeLinecap: "round" } as const;
  const pulo = ilha === 0 ? -Math.abs(Math.sin(f / 7)) * 9 : ilha === 2 ? bate * 1.5 : 0;
  return (
    <g transform={`translate(${x},${y + pulo})`}>
      <path d="M-5,6 L-6,18 H6 L5,6 Z" fill="#b45309" {...L} strokeWidth={1.5} />
      <Soldado x={0} y={0} ouro />
      {ilha === 0 ? <path d="M-5,9 L-11,-4 M5,9 L11,-4" {...braco} /> : null}
      {ilha === 1 ? (                                   // Troia: golpes de espada
        <g transform={`translate(5,9) rotate(${-55 + bate * 90})`}><path d="M0,0 H8" {...braco} /><path d="M8,0 H21" stroke="#e2e8f0" strokeWidth={3} /><path d="M8,-4 V4" stroke="#7c4a21" strokeWidth={2.5} /></g>
      ) : null}
      {ilha === 2 ? (                                   // Polifemo: picareta e lascas
        <>
          <g transform={`translate(5,9) rotate(${-80 + bate * 105})`}><path d="M0,0 H15" stroke="#7c4a21" strokeWidth={3} /><path d="M15,-8 Q21,0 15,8" fill="none" stroke="#cbd5e1" strokeWidth={3} /></g>
          {bate > 0.85 ? <path d="M18,16 l5,-5 M20,19 l7,0 M16,13 l2,-7" stroke="#fde047" strokeWidth={2} /> : null}
        </>
      ) : null}
      {ilha === 4 ? (                                   // Trinácia: lupa passando no gado
        <g transform={`translate(${9 + Math.sin(f / 11) * 5},${4 + Math.cos(f / 8) * 3})`}><circle r={5.5} fill="#bae6fd" fillOpacity={0.5} stroke="#f8fafc" strokeWidth={2} /><path d="M-4,4 L-9,9" stroke="#7c4a21" strokeWidth={3} /></g>
      ) : null}
    </g>
  );
};

// o letreiro da ilha: o que se faz ali, quantos estão, e o cronômetro do ambiente
type Ambiente = { ocupado?: boolean; leva?: number; janela?: number; ligado: boolean; proximo?: number; usos: Record<string, number> };
const situacao = (nome: string, a?: Ambiente) => {
  const agora = Date.now() / 1000, fecha = Math.max(0, ...Object.values(a?.usos ?? {})) - agora;
  const ate = new Date((agora + fecha) * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return a?.ligado ? `${nome} aberto${fecha > 0 ? ` até ${ate} ⏱ ${relogio(fecha)}` : ""}`
    : a?.proximo ? (a.proximo > agora ? `${nome} abre em ⏱ ${relogio(a.proximo - agora)}` : `${nome} na fila`) : `${nome} fechado`;
};
// os dois cronômetros grandes: quanto falta para fechar, ou para abrir de novo
const Relogios: React.FC<{ ambientes?: Record<string, Ambiente> }> = ({ ambientes }) => {
  const agora = Date.now() / 1000;
  const hora = (t: number) => new Date(t * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return (
    <g transform="translate(294,8)">
      {["dev", "qa"].map((id, k) => {
        const a = ambientes?.[id], fim = Math.max(0, ...Object.values(a?.usos ?? {}));
        const aberto = !!a?.ligado && fim > agora, espera = !aberto && (a?.proximo ?? 0) > agora;
        const [titulo, valor, sob, cor] = aberto ? ["fecha em", relogio(fim - agora), `aberto até ${hora(fim)}`, "#4ade80"]
          : espera ? ["abre em", relogio(a!.proximo! - agora), `às ${hora(a!.proximo!)}`, "#fbbf24"]
          : ["", a?.ocupado ? "com o Jano" : "abrindo…", a?.ocupado ? "testando uma entrega" : "na fila", "#f87171"];
        return (
          <g key={id} transform={`translate(${k * 160},0)`}>
            <rect width={152} height={66} rx={12} fill="#0b1224" stroke={cor} strokeWidth={2.5} />
            <text x={76} y={17} textAnchor="middle" fill="#cbd5e1" fontSize={11} fontWeight={700} letterSpacing={1}>{id.toUpperCase()} {titulo.toUpperCase()}</text>
            <text x={76} y={43} textAnchor="middle" fill={cor} fontSize={valor.includes(":") ? 26 : 19} fontWeight={800} fontFamily="ui-monospace, monospace">{valor}</text>
            <text x={76} y={59} textAnchor="middle" fill="#94a3b8" fontSize={10}>{sob}</text>
          </g>
        );
      })}
    </g>
  );
};

// Creta: Ariadne segura o fio dos pedidos ao Jano (um nó por pedido na fila, até a Trinácia, onde ele testa)
// e a Angelia leva a notícia para Ítaca quando uma entrega termina
type Fio = { fila: number; ultima: { estado: string; quando: number } | null };
const Creta: React.FC<{ fio?: Fio; testando?: boolean }> = ({ fio, testando }) => {
  const f = useCurrentFrame();
  const ini: P = [738, 606], meio: P = [590, 682], fim: P = [500, 566];
  const ponto = (t: number): P => [0, 1].map((k) => (1 - t) ** 2 * ini[k] + 2 * (1 - t) * t * meio[k] + t * t * fim[k]) as P;
  const nos = Math.min(8, fio?.fila ?? 0), ultima = fio?.ultima, bem = ultima?.estado === "promovido";
  const desde = ultima ? Date.now() / 1000 - ultima.quando : Infinity, voo = desde < 120 ? (f % 150) / 150 : null;
  return (
    <g>
      <path d={`M${ini} Q${meio} ${fim}`} fill="none" stroke="#ef4444" strokeWidth={2.5} strokeDasharray={testando ? "9 5" : undefined} strokeDashoffset={-f} />
      {Array.from({ length: nos }, (_, k) => {
        const [x, y] = ponto(0.95 - k * 0.11);
        return <circle key={k} cx={x} cy={y + Math.sin(f / 9 + k) * 2} r={5} fill="#fecaca" stroke="#991b1b" strokeWidth={2} />;
      })}
      <path d="M690,622 C700,598 748,592 790,600 C826,594 866,604 868,620 C840,636 796,628 762,636 C730,642 696,638 690,622 Z" fill="#c9a86a" {...L} />
      <g transform="translate(822,612)" fill="none" stroke="#7c4a21" strokeWidth={2.5}>{/* o labirinto */}
        <path d="M-16,8 V-14 H16 V8 H-9 V-7 H9 V1 H-2" />
      </g>
      <g transform={`translate(746,${602 + Math.sin(f / 14)})`}>{/* Ariadne */}
        <path d="M-9,18 L-3,-2 H5 L11,18 Z" fill="#7c3aed" {...L} strokeWidth={1.5} />
        <circle cx={1} cy={-10} r={8} fill="#e8b48a" {...L} strokeWidth={1.5} />
        <path d="M-8,-11 C-8,-24 11,-24 10,-10 C6,-17 -3,-17 -8,-11 Z" fill="#3b2414" />
        <path d="M-2,2 L-10,6" stroke="#e8b48a" strokeWidth={3} strokeLinecap="round" />
        <g transform={`translate(-11,7) rotate(${testando ? f * 9 : 0})`}><circle r={6} fill="#ef4444" {...L} strokeWidth={1.5} /><path d="M-4,-2 Q0,2 4,-1 M-3,3 Q1,0 4,3" fill="none" stroke="#fecaca" /></g>
      </g>
      {(() => {                                       // Angelia: parada ao lado dela, ou voando com a notícia
        const t = voo === null ? 0 : Easing.inOut(Easing.sin)(voo);
        const x = 778 + (PORTOS[0].x - 778) * t, y = 598 + (PORTOS[0].y - 598) * t - Math.sin(t * Math.PI) * 90;
        const asa = Math.sin(f / 3) * (voo === null ? 1 : 6);
        return (
          <g transform={`translate(${x},${y})`}>
            <path d={`M-4,0 Q-18,${-12 + asa} -20,${2 + asa} Q-12,2 -4,6 Z M4,0 Q18,${-12 + asa} 20,${2 + asa} Q12,2 4,6 Z`} fill="#f8fafc" {...L} strokeWidth={1.5} />
            <path d="M-5,16 L-3,0 H4 L6,16 Z" fill="#0ea5e9" {...L} strokeWidth={1.5} />
            <circle cy={-6} r={6} fill="#e8b48a" {...L} strokeWidth={1.5} />
            {voo !== null ? <text y={-18} textAnchor="middle" fontSize={15} fontWeight={800} fill={bem ? "#4ade80" : "#f87171"}>{bem ? "✔" : "✘"}</text> : null}
          </g>
        );
      })()}
      <text x={766} y={652} textAnchor="middle" fill="#fecaca" fontSize={11} fontWeight={700} stroke="#071c33" strokeWidth={3} paintOrder="stroke">
        Creta · Ariadne: {fio?.fila ? `${fio.fila} na fila` : "fila vazia"}{testando ? " · Jano testando" : ultima ? ` · última ${bem ? "aprovada" : "recusada"}` : ""}
      </text>
    </g>
  );
};

const Letreiro: React.FC<{ x: number; y: number; texto: string; nome?: string; a?: Ambiente }> = ({ x, y, texto, nome, a }) => {
  const amb = nome ? situacao(nome, a) : "";
  return (
    <g transform={`translate(${x},${y})`}>
      {texto ? <text textAnchor="middle" fill="#f8fafc" fontSize={11} fontWeight={700} stroke="#071c33" strokeWidth={3} paintOrder="stroke">{texto}</text> : null}
      {amb ? <text y={texto ? 15 : 0} textAnchor="middle" fill={a?.ligado ? "#4ade80" : "#f87171"} fontSize={12} fontWeight={700} stroke="#071c33" strokeWidth={3} paintOrder="stroke" fontFamily="ui-monospace, monospace">{amb}</text> : null}
    </g>
  );
};

const Frota: React.FC<{ viagem?: Viagem; antes: Evento[]; cais: number; ambientes?: Record<string, Ambiente> }> = ({ viagem, antes, cais, ambientes }) => {
  const f = useCurrentFrame();
  const q = viagem ? Math.min(DURA, Math.max(0, f - viagem.ini)) : 0;
  // um soldado por card: se o card aparece em duas linhas de log, vale a última
  const vao = [...new Map((viagem?.passageiros ?? []).map((e) => [e.card, e])).values()];
  const [x, y] = naRota(posicao(q));
  const a_bordo = vao.filter((e) => !chegou(q, e));
  // em cada ilha: quem desembarcou nesta viagem e quem já estava (vale a última parada de cada card)
  const onde = new Map<string, Evento>();
  [...antes, ...vao.filter((e) => chegou(q, e))].forEach((e) => onde.set(e.card, e));
  return (
    <g>
      {PORTOS.map((porto, i) => {
        const aqui = [...onde.values()].filter((e) => destino(e) % 6 === i);
        return (
          <g key={porto.nome}>
            {aqui.slice(-8).map((e, k) => {
              const x = porto.x - 33 + (k % 4) * 22, y = porto.y - 6 + Math.floor(k / 4) * 14;
              const desde = vao.includes(e) ? q - (EMBARQUE + destino(e) * PERNA - 10) : 999;
              const p = Math.min(1, Math.max(0, desde / 28));
              return p < 1
                ? <Soldado key={e.card} x={porto.x + (x - porto.x) * p} y={porto.y + 40 + (y - porto.y - 40) * p - Math.abs(Math.sin(p * Math.PI * 3)) * 6} ouro={destino(e) >= 1} />
                : <Trabalhador key={e.card} ilha={i} x={x} y={y} f={f + k * 7} />;
            })}
            <Letreiro x={porto.x} y={porto.y + 34} texto={aqui.length ? `${aqui.length} ${FAZ[i]}` : ""}
              nome={i === 2 && !ambientes?.dev?.ligado ? "DEV" : i === 4 ? "QA" : undefined} a={i === 2 ? ambientes?.dev : i === 4 ? ambientes?.qa : undefined} />
          </g>
        );
      })}
      {cais > 0 ? <text x={PORTOS[0].x} y={PORTOS[0].y - 62} textAnchor="middle" fill="#fde047" fontSize={12} fontWeight={700}>{cais} no cais, esperando o barco</text> : null}
      <g transform={`translate(${x},${y + Math.sin(f / 9) * 3}) rotate(${Math.sin(f / 13) * 3})`}>
        <path d="M0,-6 V-74" stroke="#7c4a21" strokeWidth={5} strokeLinecap="round" />
        <path d={`M3,-72 C${34 + Math.sin(f / 7) * 5},-62 ${34 + Math.sin(f / 7) * 5},-40 3,-28 Z`} fill="#fef3c7" {...L} />
        <g transform="translate(-16,-30) scale(0.34)"><Rosto id="odisseu" f={f} clip="rio-od" /></g>
        <path d="M-44,-12 C-34,14 34,14 46,-14 L52,-26 L36,-12 L-36,-10 L-50,-24 Z" fill="#9a5b2e" {...L} />
        {a_bordo.slice(0, DESENHADOS).map((e, k) => <Soldado key={e.id} x={banco(k)[0]} y={banco(k)[1]} ouro={posicao(q) >= 1} />)}
        {Math.abs(posicao(q) - 5) < 0.6 ? (
          <text y={-104} textAnchor="middle" fill="#fde047" fontSize={12} fontWeight={700}>cera nos ouvidos, passando de boa</text>
        ) : null}
        {a_bordo.length ? (
        <g transform="translate(0,-90)">
          <rect x={-52} y={-13} width={104} height={20} rx={10} fill="#fef3c7" {...L} strokeWidth={2} />
          <text textAnchor="middle" y={2} fontSize={12} fontWeight={700} fill={LINHA}>{a_bordo.length} {a_bordo.length === 1 ? "soldado" : "soldados"}</text>
        </g>
        ) : null}
      </g>
    </g>
  );
};

// os cards novos chegando em Ítaca: entram andando pelo oeste e ficam marcados por um tempo
const Berco: React.FC<{ nascidos: Nascido[]; agora?: number }> = ({ nascidos, agora }) => {
  const f = useCurrentFrame(), p0 = PORTOS[0];
  const novos = nascidos.filter((n) => !n.de && f - n.chegou < BERCO);
  return (
    <g>
      {novos.slice(-8).map((n, k) => {
        const p = Math.min(1, Math.max(0, (f - n.chegou - k * 6) / 60));
        const x = p0.x - 92 + (k % 3) * 17, y = p0.y - 26 + Math.floor(k / 3) * 22;
        return <Soldado key={n.id} x={x - 90 * (1 - p)} y={y - (p < 1 ? Math.abs(Math.sin(p * Math.PI * 5)) * 7 : 0)} />;
      })}
      {novos.length ? <text x={p0.x - 75} y={p0.y - 46} textAnchor="middle" fill="#4ade80" fontSize={13} fontWeight={800} stroke="#071c33" strokeWidth={3} paintOrder="stroke">✨ +{novos.length} {novos.length === 1 ? "nasceu" : "nasceram"}</text> : null}
      {agora !== undefined ? <text x={p0.x} y={p0.y - 78} textAnchor="middle" fill="#f8fafc" fontSize={12} fontWeight={700} stroke="#071c33" strokeWidth={3} paintOrder="stroke">{agora} em Ítaca</text> : null}
    </g>
  );
};

// os três destinos fora da rota e quem está indo para lá
const Limbos: React.FC<{ nascidos: Nascido[]; vivo?: Record<string, number | undefined> }> = ({ nascidos, vivo }) => {
  const f = useCurrentFrame();
  return (
    <g>
      {Object.entries(LIMBOS).map(([id, l]) => {
        const n = vivo?.[id] ?? 0;
        return (
          <g key={id} transform={`translate(${l.x},${l.y})`}>
            <ellipse rx={50} ry={17} fill={id === "hades" ? "#475569" : "#c9a86a"} {...L} />
            <ellipse cy={-3} rx={36} ry={10} fill={id === "elisios" ? "#eab308" : id === "hades" ? "#1e293b" : "#4d7c46"} />
            {id === "cila" ? (
              <g>
                <g transform={`translate(30,-4) rotate(${f * 4})`} fill="none" stroke="#bae6fd" strokeWidth={2.5}><circle r={13} strokeDasharray="20 9" /><circle r={6} strokeDasharray="10 6" /></g>
                {[-1, 0, 1].map((k) => <path key={k} d={`M-36,-6 q${-8 + k * 12},-22 ${k * 14 + Math.sin(f / 8 + k) * 5},-32`} fill="none" stroke="#e11d48" strokeWidth={4} strokeLinecap="round" />)}
              </g>
            ) : null}
            {Array.from({ length: Math.min(4, n) }, (_, k) => (
              <g key={k} opacity={id === "hades" ? 0.4 : 1}>
                <Soldado x={-24 + k * 16} y={-20 + Math.sin(f / (id === "cila" ? 4 : 14) + k * 2) * (id === "elisios" ? 2 : 4)} ouro={id === "elisios"} />
              </g>
            ))}
            <text y={30} textAnchor="middle" fill={l.cor} fontSize={12} fontWeight={700} stroke="#071c33" strokeWidth={3} paintOrder="stroke">{l.nome}</text>
            <text y={44} textAnchor="middle" fill="#f8fafc" fontSize={11} stroke="#071c33" strokeWidth={3} paintOrder="stroke">{n.toLocaleString("pt-BR")} {l.conta}</text>
          </g>
        );
      })}
      {nascidos.filter((x) => x.de && x.para in LIMBOS && f - x.chegou >= 0 && f - x.chegou < 120).slice(-10).map((x, k) => {
        const origem = PORTOS[(PARADA[x.de] ?? 0) % 6], fim = LIMBOS[x.para], p = Easing.inOut(Easing.sin)(Math.min(1, (f - x.chegou) / 110));
        return <Soldado key={x.id} x={origem.x + (fim.x - origem.x) * p + k * 9} y={origem.y + (fim.y - 20 - origem.y) * p - Math.sin(p * Math.PI) * 60} ouro={x.para === "elisios"} />;
      })}
    </g>
  );
};

export const Rio: React.FC<{ d: Dados; viagem?: Viagem; antes?: Evento[]; cais?: number; nascidos?: Nascido[] }> = ({ d, viagem, antes = [], cais = 0, nascidos = [] }) => {
  const f = useCurrentFrame();
  const vivo = (d.ambientes as unknown as { itaca?: { agora: number; nascidos: number; elisios?: number; cila?: number; hades?: number } })?.itaca;
  const larg = (v: number) => Math.max(5, (16 * v) / (d.cards || 1));
  // a corrente entre os portos tem a largura do que passa por ela
  const correntes = [d.cards, d.refinados, d.dev + d.feitos, d.feitos, d.feitos, d.feitos].map(larg);
  const placas: [number, number, string, number, string, string?][] = [
    [24, 404, "Ítaca · Nascidos", vivo?.nascidos ?? d.cards, "#fbbf24", "cards"],
    [628, 44, "Troia · Refinados", d.refinados, "#38bdf8"],
    [770, 406, "Polifemo · Em dev", d.dev, "#fb923c"],
    [756, 548, "Circe · Com erro", d.com_erro, "#c084fc"],
    [546, 588, "Trinácia · QA", d.qa, "#fde047", "entregas"],
    [46, 590, "Sereias · Passaram", d.prod, "#2dd4bf", "entregas"],
    [24, 186, "Concluídos", vivo?.elisios ?? d.feitos, "#34d399", "cards"],
  ];
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#10325a 0%, #0b2a4a 45%, #071c33 100%)", borderRadius: 14, fontFamily: "system-ui, sans-serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="100%">
        {Array.from({ length: 46 }, (_, k) => {
          const x = (k * 167 + f * 0.4) % (W + 60) - 30, y = 30 + ((k * 89) % (H - 60));
          return <path key={k} d={`M${x},${y} q8,-6 16,0 q8,6 16,0`} fill="none" stroke="#7dd3fc" strokeWidth={1.6} opacity={0.2} />;
        })}
        <Mapa />
        {correntes.map((w, i) => (
          <g key={i}>
            <path d={linha(i)} fill="none" stroke="#38bdf8" strokeWidth={w} strokeLinecap="round" opacity={0.55} />
            <path d={linha(i)} fill="none" stroke="#e0f2fe" strokeWidth={2} strokeDasharray="10 16" strokeDashoffset={-f * 1.4} />
          </g>
        ))}
        {PORTOS.map((p, i) => <Ilha key={p.nome} x={p.x} y={p.y}>{cenas(f)[i]}</Ilha>)}
        <Frota viagem={viagem} antes={antes} cais={cais} ambientes={d.ambientes} />
        <Berco nascidos={nascidos} agora={vivo?.agora} />
        <Limbos nascidos={nascidos} vivo={vivo} />
        <Creta fio={(d.ambientes as unknown as { ariadne?: Fio })?.ariadne} testando={d.ambientes?.qa?.ocupado} />
        <Relogios ambientes={d.ambientes} />
        {(() => {
          // a cena é da hora dela: só com o DEV aberto, do começo, seguindo o cronômetro; por cima do mapa e do barco
          const dev = d.ambientes?.dev;
          if (!dev?.ligado) return null;
          const janela = dev.janela ?? JANELA, resta = (dev.usos?.agenda ?? 0) - Date.now() / 1000;
          if (resta <= 0) return null;                  // aberto fora da agenda não é a hora da história
          return <CenaPolifemo f={f} q={Math.max(0, janela - resta) * 30} cada={(janela * 30) / MOMENTOS.length} dev={d.dev} ambiente={`⏱ ${relogio(resta)}`} leva={dev.leva} aberto x={296} y={146} />;
        })()}
        <Placa x={24} y={136} nome="Épicos" v={d.epicos} cor="#fbbf24" entra={4} />
        {placas.map(([x, y, nome, v, cor, sufixo], k) => <Placa key={nome} x={x} y={y} nome={nome} v={v} cor={cor} sufixo={sufixo} entra={10 + k * 10} />)}
      </svg>
    </AbsoluteFill>
  );
};
