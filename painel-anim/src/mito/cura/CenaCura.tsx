import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, OURO, PX, SANS, useDesde } from "../Palco";
import { Legenda, Selo, entre, estala, fase, freia, suave } from "../cinema";
import { Heroi, type Atuacao, type Traje } from "../oficios/Heroi";
import { Rosto } from "../oficios/rostos";
import { milhar, nomeDe, quando, type Consulta, type Etapa } from "./dados";

// ⚕️ O Templo de Asclépio (o Asclepieion). O Zeus manda para a maca o agente que mais erra. Pelo agy:
//   Asclépio, de cajado com a serpente, examina: as provas (erros do Tártaro, reclamações do Sócrates) saem do paciente;
//   Palamedes, que inventou pesos e medidas, põe as regras na balança e só passa o que a prova sustenta;
//   Mentor escreve o manual novo no pergaminho, que voa até a maca. Um dia depois se vê se o paciente melhorou.
// Ao vivo a cena segue a etapa real (andamento); parada, conta de novo a última consulta; sem cota, os três dormem.

/** `inicio`: quadro em que a história começou (os testes fotografam um momento exato); sem ele, conta desde que mudou. */
export type PropsCura = { c: Consulta; inicio?: number };

const CHAO = 318;                                  // a legenda ocupa a faixa de baixo
const ESC = 0.8;
export const X = { maca: 185, asclepio: 430, palamedes: 720, mentor: 1000, atril: 1112 };
// marcações da consulta contada de novo (30 quadros por segundo)
export const T = { a0: 20, a1: 175, b0: 175, b1: 340, c0: 340, c1: 490, d0: 490, d1: 600, fim: 690 };

const TRAJE: Record<Etapa, Traje> = {
  asclepio: { manto: "#0f766e", cabelo: "#e7e5e4", barba: true, cabeca: "louro", tunica: "#ecfdf5" },
  palamedes: { manto: "#b45309", cabelo: "#3b2416", tunica: "#fff7ed", cabeca: "diadema" },
  mentor: { manto: "#1e3a8a", cabelo: "#f8fafc", barba: true, estilo: "longo", tunica: "#e0e7ff" },
};
const COR: Record<Etapa, string> = { asclepio: "#0f766e", palamedes: "#b45309", mentor: "#1e3a8a" };
const PAPEL: Record<Etapa, string> = { asclepio: "ANALISA", palamedes: "CONFIRMA", mentor: "EXECUTA" };
const NOME: Record<Etapa, string> = { asclepio: "Asclépio", palamedes: "Palamedes", mentor: "Mentor" };
const DESFECHO = {
  aplicada: { cor: "#0f766e", texto: "EM OBSERVAÇÃO" },
  mantida: { cor: "#16a34a", texto: "CURADO" },
  revertida: { cor: "#7c3aed", texto: "VOLTOU O ANTIGO" },
  piorou: { cor: "#b45309", texto: "PIOROU" },
  recusada: { cor: "#b91c1c", texto: "RECUSADO" },
  erro: { cor: "#7f1d1d", texto: "ERRO → TÁRTARO" },
};
const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

// ---------------------------------------------------------------- o templo
const Templo: React.FC<{ f: number; noite: boolean }> = React.memo(({ f, noite }) => (
  <g>
    <defs>
      <linearGradient id="cura-parede" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={noite ? "#2a2342" : "#f6e7c8"} /><stop offset="1" stopColor={noite ? "#463a5e" : "#e9cf9f"} /></linearGradient>
      <radialGradient id="cura-luz" cx="0.5" cy="0.2" r="0.7"><stop offset="0" stopColor="#fff7d6" stopOpacity={noite ? 0.12 : 0.75} /><stop offset="1" stopColor="#fff7d6" stopOpacity={0} /></radialGradient>
    </defs>
    <rect x={0} y={0} width={1280} height={400} fill="url(#cura-parede)" />
    {/* porta do fundo aberta para o bosque sagrado */}
    <g transform="translate(575 0)">
      <path d="M0,300 V110 Q65,40 130,110 V300 Z" fill={noite ? "#1b1640" : "#9fd4f5"} stroke={LINHA} strokeWidth={3.5} />
      {noite ? Array.from({ length: 9 }, (_, k) => <circle key={k} cx={18 + ((k * 37) % 100)} cy={90 + ((k * 29) % 90)} r={1.6} fill="#fff" opacity={0.4 + 0.5 * Math.abs(Math.sin(f / 20 + k))} />)
        : <g><circle cx={95} cy={105} r={16} fill="#fde68a" /><path d="M0,300 V230 Q30,200 60,222 Q90,196 130,226 V300 Z" fill="#4d9b4f" /></g>}
      {[18, 112].map((x) => <path key={x} d={`M${x},300 V${noite ? 170 : 160}`} stroke="#3f6b3f" strokeWidth={8} />)}
    </g>
    <rect x={0} y={0} width={1280} height={400} fill="url(#cura-luz)" />
    {/* friso com serpentes */}
    <rect x={0} y={0} width={1280} height={30} fill={noite ? "#3b2f55" : "#d9b77a"} stroke={LINHA} strokeWidth={3} />
    {Array.from({ length: 16 }, (_, k) => <path key={k} d={`M${k * 82 + 6},18 q10,-12 20,0 t20,0 t20,0`} fill="none" stroke={noite ? "#8b7bb0" : "#0f766e"} strokeWidth={3.2} strokeLinecap="round" />)}
    {/* colunas */}
    {[40, 345, 905, 1240].map((x) => (
      <g key={x} transform={`translate(${x} 0)`} stroke={LINHA} strokeWidth={3}>
        <rect x={-19} y={46} width={38} height={CHAO - 60} fill={noite ? "#cfc6dc" : "#f3ead6"} />
        {[-9, 0, 9].map((d) => <line key={d} x1={d} y1={52} x2={d} y2={CHAO - 18} stroke={noite ? "#a89bbd" : "#d8c8a8"} strokeWidth={3} />)}
        <rect x={-30} y={30} width={60} height={16} fill={noite ? "#e2dbeb" : "#fbf6ea"} />
        <rect x={-26} y={CHAO - 14} width={52} height={14} fill={noite ? "#e2dbeb" : "#fbf6ea"} />
      </g>
    ))}
    {/* lamparinas */}
    {[200, 1150].map((x, k) => (
      <g key={x} transform={`translate(${x} 30)`}>
        <line x1={0} y1={0} x2={0} y2={46} stroke={LINHA} strokeWidth={2} />
        <path d="M-16,52 Q0,64 16,52 L10,46 H-10 Z" fill="#b8863b" stroke={LINHA} strokeWidth={2.5} />
        <path d={`M0,${46 - 14 - Math.sin(f / 4 + k) * 3} Q7,40 0,46 Q-7,40 0,${46 - 14 - Math.sin(f / 4 + k) * 3}`} fill="#f97316" />
        <circle cx={0} cy={36} r={26} fill="#fde68a" opacity={noite ? 0.25 : 0.12} />
      </g>
    ))}
    {/* chão */}
    <rect x={0} y={CHAO} width={1280} height={82} fill={noite ? "#5c4f73" : "#e4d3b0"} />
    <line x1={0} y1={CHAO} x2={1280} y2={CHAO} stroke={LINHA} strokeWidth={3} />
  </g>
));

/** Incenso do braseiro: fumaça que sobe em S. */
const Braseiro: React.FC<{ f: number; x: number }> = ({ f, x }) => (
  <g transform={`translate(${x} ${CHAO})`}>
    {Array.from({ length: 5 }, (_, k) => { const t = ((f + k * 22) % 110) / 110; return <circle key={k} cx={Math.sin(t * 7 + k) * 10 * t} cy={-52 - t * 120} r={6 + t * 12} fill="#e5e7eb" opacity={0.5 * (1 - t)} />; })}
    <path d="M-22,-50 H22 L14,-30 H-14 Z" fill="#b8863b" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
    <path d={`M-10,-50 Q-4,${-64 - Math.sin(f / 3) * 4} 0,-50 Q6,${-60 - Math.cos(f / 4) * 4} 10,-50`} fill="#f97316" stroke={LINHA} strokeWidth={1.5} />
    <path d="M-4,-30 L-12,0 M4,-30 L12,0 M-14,0 H14" stroke={LINHA} strokeWidth={4} strokeLinecap="round" />
  </g>
);

// ---------------------------------------------------------------- os objetos
/** Cajado de Asclépio com a serpente enrolada; a língua sai de vez em quando. */
const Cajado: React.FC<{ f: number; dorme: boolean }> = ({ f, dorme }) => {
  const onda = (y: number) => Math.sin(y / 14 + f / 9) * 11;
  const pts = Array.from({ length: 15 }, (_, k) => { const y = 96 - k * 11; return `${onda(y)},${y}`; }).join(" ");
  const cab = dorme ? { x: 14, y: -40 } : { x: 18 + Math.sin(f / 15) * 4, y: -78 + Math.cos(f / 19) * 3 };
  return (
    <g>
      <line x1={0} y1={-70} x2={0} y2={110} stroke={LINHA} strokeWidth={11} strokeLinecap="round" />
      <line x1={0} y1={-70} x2={0} y2={110} stroke="#8b5a2b" strokeWidth={6.5} strokeLinecap="round" />
      <polyline points={pts} fill="none" stroke={LINHA} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" />
      <polyline points={pts} fill="none" stroke="#22a35a" strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
      <path d={`M${onda(-58)},-58 Q${cab.x - 6},${cab.y + 14} ${cab.x},${cab.y}`} fill="none" stroke={LINHA} strokeWidth={10} strokeLinecap="round" />
      <path d={`M${onda(-58)},-58 Q${cab.x - 6},${cab.y + 14} ${cab.x},${cab.y}`} fill="none" stroke="#22a35a" strokeWidth={6} strokeLinecap="round" />
      <ellipse cx={cab.x + 4} cy={cab.y} rx={9} ry={6} fill="#22a35a" stroke={LINHA} strokeWidth={2.4} />
      {dorme ? <line x1={cab.x + 3} y1={cab.y - 2} x2={cab.x + 9} y2={cab.y - 2} stroke={LINHA} strokeWidth={2} /> : <circle cx={cab.x + 6} cy={cab.y - 2} r={1.8} fill={LINHA} />}
      {!dorme && f % 70 < 9 ? <path d={`M${cab.x + 12},${cab.y + 1} l9,0 l4,-3 M${cab.x + 21},${cab.y + 1} l4,3`} stroke="#dc2626" strokeWidth={1.8} fill="none" strokeLinecap="round" /> : null}
    </g>
  );
};

/** Balança de Palamedes: `n` tábuas de regra no prato esquerdo, a PROVA no direito. inclina -1..1. */
const Balanca: React.FC<{ f: number; inclina: number; n: number; brilho: number; cor: string }> = ({ f, inclina, n, brilho, cor }) => {
  const ang = inclina * 18 + Math.sin(f / 17) * 1.2, rad = (ang * Math.PI) / 180, L = 64;
  const pE = { x: -Math.cos(rad) * L, y: 14 - Math.sin(rad) * L }, pD = { x: Math.cos(rad) * L, y: 14 + Math.sin(rad) * L };
  const prato = (p: { x: number; y: number }, dentro: React.ReactNode, k: number) => (
    <g key={k}>
      <path d={`M${p.x},${p.y} L${p.x - 26},${p.y + 50} M${p.x},${p.y} L${p.x + 26},${p.y + 50}`} stroke={LINHA} strokeWidth={2} />
      <g transform={`translate(${p.x} ${p.y + 50})`}>{dentro}<path d="M-32,0 Q0,18 32,0 Z" fill={OURO} stroke={LINHA} strokeWidth={2.6} /></g>
    </g>
  );
  return (
    <g>
      {brilho > 0 ? <circle cx={0} cy={30} r={90} fill={cor} opacity={0.18 * brilho} /> : null}
      <line x1={0} y1={-6} x2={0} y2={14} stroke={LINHA} strokeWidth={5} />
      <line x1={pE.x} y1={pE.y} x2={pD.x} y2={pD.y} stroke={LINHA} strokeWidth={8} strokeLinecap="round" />
      <line x1={pE.x} y1={pE.y} x2={pD.x} y2={pD.y} stroke={OURO} strokeWidth={4.5} strokeLinecap="round" />
      <circle cx={0} cy={14} r={6} fill={OURO} stroke={LINHA} strokeWidth={2.4} />
      {prato(pE, <g>{Array.from({ length: Math.min(4, n) }, (_, k) => <rect key={k} x={-14 + (k % 2) * 6} y={-12 - k * 9} width={24} height={10} rx={2} fill="#fef3c7" stroke={LINHA} strokeWidth={1.8} />)}</g>, 0)}
      {prato(pD, <g><path d="M-14,0 L-10,-20 H10 L14,0 Z" fill="#94a3b8" stroke={LINHA} strokeWidth={2} /><text y={-6} textAnchor="middle" fontFamily={PX} fontSize={6} fill={LINHA}>PROVA</text></g>, 1)}
    </g>
  );
};

/** Atril com o pergaminho; `linhas` escritas de 0 a n. */
const Atril: React.FC<{ linhas: number; n: number; some: number }> = ({ linhas, n, some }) => (
  <g transform={`translate(${X.atril} ${CHAO})`}>
    <path d="M-6,0 V-96 M6,0 V-96 M-30,0 H30" stroke={LINHA} strokeWidth={6} strokeLinecap="round" />
    <path d="M-6,0 V-96 M6,0 V-96" stroke="#8b5a2b" strokeWidth={3} />
    <g transform="translate(0 -104) rotate(-14)">
      <rect x={-48} y={-34} width={96} height={46} rx={4} fill="#8b5a2b" stroke={LINHA} strokeWidth={3} />
      <g opacity={1 - some}>
        <rect x={-42} y={-46} width={84} height={56} rx={3} fill="#fdf6e3" stroke={LINHA} strokeWidth={2.4} />
        {[-46, 10].map((y) => <rect key={y} x={-46} y={y - 4} width={92} height={8} rx={4} fill="#efe0bd" stroke={LINHA} strokeWidth={2} />)}
        <text x={-36} y={-31} fontFamily={PX} fontSize={6} fill={LINHA}>MANUAL.md</text>
        {Array.from({ length: n }, (_, k) => { const w = Math.max(0, Math.min(1, linhas - k)); return w > 0 ? <line key={k} x1={-36} y1={-22 + k * 6} x2={-36 + 70 * w * (k % 3 === 2 ? 0.6 : 1)} y2={-22 + k * 6} stroke="#334155" strokeWidth={2} strokeLinecap="round" /> : null; })}
      </g>
    </g>
  </g>
);

/** Pergaminho enrolado (o manual novo) voando. */
const Rolo: React.FC<{ x: number; y: number; giro: number }> = ({ x, y, giro }) => (
  <g transform={`translate(${x} ${y}) rotate(${giro})`}>
    <rect x={-26} y={-10} width={52} height={20} fill="#fdf6e3" stroke={LINHA} strokeWidth={2.6} />
    {[-28, 28].map((x) => <rect key={x} x={x - 4} y={-13} width={8} height={26} rx={3} fill="#8b5a2b" stroke={LINHA} strokeWidth={2.2} />)}
    <line x1={-18} y1={-3} x2={16} y2={-3} stroke="#94a3b8" strokeWidth={2} /><line x1={-18} y1={3} x2={8} y2={3} stroke="#94a3b8" strokeWidth={2} />
    <circle cx={6} cy={10} r={6} fill="#b91c1c" stroke={LINHA} strokeWidth={1.8} />
  </g>
);

/** Ficha de prova (vermelha) ou de regra (dourada) voando de `a` para `b`. */
const Ficha: React.FC<{ texto: string; a: { x: number; y: number }; b: { x: number; y: number }; k: number; cor: string; fundo: string }> = ({ texto, a, b, k, cor, fundo }) => {
  if (k <= 0) return null;
  const q = freia(Math.min(1, k)), x = entre(a.x, b.x, q), y = entre(a.y, b.y, q) - Math.sin(q * Math.PI) * 60;
  const w = Math.min(210, texto.length * 7 + 22);
  return (
    <g transform={`translate(${x} ${y}) scale(${estala(Math.min(1, k * 3))})`}>
      <rect x={-w / 2} y={-12} width={w} height={24} rx={6} fill={fundo} stroke={LINHA} strokeWidth={2.4} />
      <rect x={-w / 2} y={-12} width={7} height={24} rx={3} fill={cor} />
      <text x={-w / 2 + 14} y={5} fontFamily={SANS} fontSize={12} fontWeight={700} fill={LINHA}>{texto}</text>
    </g>
  );
};

const Zzz: React.FC<{ f: number; x: number; y: number }> = ({ f, x, y }) => (
  <g>{[0, 1, 2].map((k) => { const t = ((f + k * 25) % 75) / 75; return <text key={k} x={x + t * 30} y={y - t * 40} fontFamily={PX} fontSize={13 + t * 10} fill="#fff" stroke={LINHA} strokeWidth={1.4} paintOrder="stroke" opacity={1 - t * 0.8}>z</text>; })}</g>
);

/** Plaquinha com o nome em cima da cabeça; acende quando é a vez dele. */
const Nome: React.FC<{ e: Etapa; vez: boolean; f: number }> = ({ e, vez, f }) => {
  const w = NOME[e].length * 11 + PAPEL[e].length * 7 + 36;
  return (
    <g transform={`translate(${X[e]} ${92 - (vez ? Math.abs(Math.sin(f / 9)) * 4 : 0)})`} opacity={vez ? 1 : 0.78}>
      <rect x={-w / 2} y={-14} width={w} height={28} rx={9} fill={vez ? COR[e] : "#fffaf0"} stroke={LINHA} strokeWidth={2.6} />
      <text x={-w / 2 + 12} y={5} fontFamily={SANS} fontSize={15} fontWeight={900} fill={vez ? "#fff" : LINHA}>{NOME[e]}</text>
      <text x={w / 2 - 10} y={4} textAnchor="end" fontFamily={PX} fontSize={7} fill={vez ? "#fff" : COR[e]}>{PAPEL[e]}</text>
    </g>
  );
};

// ---------------------------------------------------------------- a cena
export const CenaCura: React.FC<PropsCura> = ({ c, inicio }) => {
  const f = useCurrentFrame();
  const d0 = useDesde(c.chave + (c.etapa ?? "")), desde = inicio == null ? d0 : Math.max(0, f - inicio);
  const dormem = c.modo === "sem_cota";
  const vivo = c.modo === "ao_vivo";
  // até onde a história vai: recusada para em Palamedes; erro para em quem errou
  const para = c.desfecho === "recusada" ? T.b1 + 70 : c.desfecho === "erro" ? ({ asclepio: T.a1, palamedes: T.b1, mentor: T.c1 } as const)[c.etapaErro ?? "asclepio"] + 40 : T.fim;
  const ciclo = para + 120;
  // ao vivo: o relógio fica dentro da etapa de agora e repete o gesto dela
  const ini = { asclepio: T.a0, palamedes: T.b0, mentor: T.c0 } as const, dur = { asclepio: T.a1 - T.a0, palamedes: T.b1 - T.b0 - 40, mentor: T.c1 - T.c0 } as const;
  const t = vivo && c.etapa ? ini[c.etapa] + (desde % dur[c.etapa]) : c.modo === "replay" ? Math.min(desde % ciclo, para) : -1;
  const vezT: Etapa | null = t < 0 ? null : t < T.a1 ? "asclepio" : t < T.b1 ? "palamedes" : t < T.c1 ? "mentor" : null;
  const vez: Etapa | null = vivo ? c.etapa : c.desfecho === "erro" && t >= para - 40 ? c.etapaErro ?? "asclepio" : vezT;
  const des = c.modo === "replay" && c.desfecho ? DESFECHO[c.desfecho] : null;
  const curou = c.modo === "replay" && (c.desfecho === "aplicada" || c.desfecho === "mantida") && t >= T.d0 + 60;

  // as provas: o que Asclépio tirou do paciente (ou o geral, quando o agy ainda não falou)
  const provas = (c.provas.length ? c.provas : ["erros no Tártaro", "reclamações do Sócrates"]).slice(0, 4).map((p) => curto(p, 28));
  const regras = Math.max(1, Math.min(4, c.regras.length || (vivo ? 3 : 1)));
  const cabPac = { x: X.maca - 84, y: CHAO - 128 };
  const pilha = (k: number) => ({ x: 575, y: 130 + k * 30 });

  // atuação de cada um
  const A: Atuacao = { mao: { x: 62, y: -128 }, maoE: { x: -40, y: -70 }, testa: vez === "asclepio" ? 0.6 : 0, boca: vez === "asclepio" && !vivo ? Math.abs(Math.sin(f / 4)) * 0.5 : 0, inclina: vez === "asclepio" ? -4 : 0, olhar: 1, dorme: dormem, feliz: curou };
  const tb = fase(t, T.b0, T.b1 - 40);
  const recusa = c.desfecho === "recusada" && t >= T.b1 - 40;
  const inclina = vez === "palamedes" ? (vivo ? Math.sin(f / 20) * 0.6 : entre(-0.8, recusa ? 0.9 : 0, suave(tb))) : recusa ? 0.9 : 0;
  const P: Atuacao = { mao: { x: 70, y: -150 }, maoE: { x: -50, y: -96 }, testa: vez === "palamedes" ? 0.8 : 0, boca: 0, inclina: 0, olhar: vez === "palamedes" ? 0.6 : -1, dorme: dormem, feliz: !recusa && t >= T.b1 - 30 && t < T.c1 };
  const chegouMentor = vivo ? c.etapa === "mentor" : c.desfecho !== "recusada" && !(c.desfecho === "erro" && c.etapaErro !== "mentor");
  const escreve = !chegouMentor ? 0 : vez === "mentor" ? (vivo ? (desde % 90) / 90 : fase(t, T.c0, T.c1 - 20)) : t >= T.c1 ? 1 : 0;
  const pena = { x: 84 + Math.sin(f / 2.2) * (vez === "mentor" ? 7 : 0), y: -128 + (vez === "mentor" ? (escreve * 6) % 6 : 0) };
  const M: Atuacao = { mao: pena, maoE: { x: -46, y: -80 }, testa: vez === "mentor" ? 0.4 : 0, boca: 0, inclina: vez === "mentor" ? 5 : 0, olhar: 1, dorme: dormem, feliz: curou };
  const voa = c.modo === "replay" && !["recusada", "erro"].includes(c.desfecho ?? "") ? fase(t, T.d0, T.d0 + 55) : 0;
  const nLinhas = 6 + regras * 2;

  // legenda (o relógio da etapa anda entre uma leitura da API e outra)
  const r0 = useDesde(c.desde), seg0 = c.desde + (inicio == null ? r0 / 30 : 0);
  const pac = nomeDe(c.paciente);
  let quem = "ZEUS", cor = "#b45309", texto = c.proximo ? `O Zeus mandou ${nomeDe(c.proximo.agente)} para a maca: ${milhar(c.proximo.pontos)} pontos de problema. A consulta é todo dia às 14:30.` : "Ninguém na maca: nenhum agente com problema que o manual resolva.";
  if (dormem) { quem = "AGY SEM COTA"; cor = "#4338ca"; texto = `Os três descansam até ${quando(c.semCotaAte ?? 0)}. ${c.proximo ? `O próximo paciente é ${nomeDe(c.proximo.agente)}, com ${milhar(c.proximo.pontos)} pontos de problema.` : ""}`; }
  else if (vivo && c.etapa) {
    quem = NOME[c.etapa].toUpperCase(); cor = COR[c.etapa];
    const min = Math.floor(seg0 / 60), seg = Math.floor(seg0 % 60);
    texto = (c.etapa === "asclepio" ? `examina o manual de ${pac}, os erros dele no Tártaro e as reclamações do Sócrates`
      : c.etapa === "palamedes" ? `confere o diagnóstico de ${pac}: só passa a regra que a prova sustenta`
      : `reescreve o manual de ${pac} com as regras confirmadas`) + ` (pel${c.motor === "agy" ? "o agy" : "a NVIDIA"}, há ${min ? `${min} min ` : ""}${seg} s)`;
  } else if (c.modo === "replay" && t >= 0) {
    if (t < T.a1) { quem = "ASCLÉPIO"; cor = COR.asclepio; texto = c.diagnostico || `examinou ${pac}`; }
    else if (t < T.b1) { quem = "PALAMEDES"; cor = COR.palamedes; texto = c.motivo || (c.desfecho === "recusada" ? "sem prova, não passa" : `${c.regras.length} regra(s) confirmada(s)`); }
    else if (t < T.c1) { quem = "MENTOR"; cor = COR.mentor; texto = c.resumo || c.regras.join("; "); }
    else { quem = pac.toUpperCase(); cor = des?.cor ?? "#0f766e"; texto = c.desfecho === "mantida" ? `Melhorou: de ${milhar(c.pontos ?? 0)} para ${milhar(c.pontosDepois ?? 0)} pontos de problema. O manual novo fica.`
      : c.desfecho === "revertida" ? `Piorou (${milhar(c.pontos ?? 0)} → ${milhar(c.pontosDepois ?? 0)} pontos): o manual antigo voltou.`
      : c.desfecho === "piorou" ? `Piorou (${milhar(c.pontos ?? 0)} → ${milhar(c.pontosDepois ?? 0)} pontos), mas alguém editou o manual depois: a edição ficou.`
      : `Manual novo no lugar. Em observação por 1 dia: se piorar, o antigo volta.${c.fora.length ? ` Fora do manual: ${c.fora[0]}` : ""}`; }
    if (c.desfecho === "recusada" && t >= T.b1 && c.fora.length) { quem = "ASCLÉPIO"; cor = COR.asclepio; texto = `Não é do manual: ${c.fora.join("; ")}`; }
    if (c.desfecho === "erro" && t >= para - 40) { const e = c.etapaErro ?? "asclepio"; quem = NOME[e].toUpperCase(); cor = "#7f1d1d"; texto = `Deu erro e foi para o Tártaro: ${c.erro || "sem mensagem"}`; }
  }
  const l0 = useDesde(quem + texto), tLeg = inicio == null ? l0 : 999;

  // saúde do paciente
  const mal = c.pontos ?? 0;
  const pulso = curou ? 0 : Math.abs(Math.sin(f / 8));

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%" style={{ display: "block" }}>
      <Templo f={f} noite={dormem} />
      <Braseiro f={f} x={505} />
      <Braseiro f={f + 40} x={850} />

      {/* placa do templo */}
      <g transform="translate(64 44)">
        <rect x={0} y={0} width={290} height={52} rx={10} fill="#fffaf0" stroke={LINHA} strokeWidth={3} />
        <rect x={0} y={0} width={10} height={52} rx={4} fill="#0f766e" stroke={LINHA} strokeWidth={3} />
        <text x={24} y={24} fontFamily={PX} fontSize={12} fill={LINHA}>TEMPLO DE ASCLÉPIO</text>
        <text x={24} y={43} fontFamily={SANS} fontSize={13} fill="#4b4453">{`cura o manual de quem erra · ${c.motor}`}</text>
      </g>
      {/* estado, no canto */}
      <g transform="translate(1048 44)">
        <rect x={0} y={0} width={200} height={34} rx={9} fill={dormem ? "#312e81" : vivo ? "#0f766e" : "#fffaf0"} stroke={LINHA} strokeWidth={2.6} />
        {vivo ? <circle cx={18} cy={17} r={6} fill="#4ade80" opacity={0.5 + 0.5 * Math.abs(Math.sin(f / 6))} stroke={LINHA} strokeWidth={1.5} /> : null}
        <text x={vivo ? 32 : 14} y={22} fontFamily={PX} fontSize={8.5} fill={dormem || vivo ? "#fff" : LINHA}>{dormem ? `SEM COTA · ${quando(c.semCotaAte ?? 0)}` : vivo ? "EM CONSULTA" : c.modo === "replay" ? "ÚLTIMA CONSULTA" : "PRÓXIMA ÀS 14:30"}</text>
      </g>

      {/* a maca com o paciente */}
      {c.paciente ? (
        <g>
          {curou ? <ellipse cx={X.maca} cy={CHAO - 70} rx={150} ry={70} fill="#4ade80" opacity={0.18 + 0.08 * Math.sin(f / 10)} /> : null}
          <ellipse cx={X.maca - 92} cy={CHAO - 80} rx={42} ry={16} fill="#fdf6e3" stroke={LINHA} strokeWidth={3} />
          <g transform={`translate(${cabPac.x} ${cabPac.y}) rotate(-20) scale(0.9)`}><Rosto id={c.paciente === "semideus" ? "semideuses" : c.paciente} f={f} clip="cura-pac" h={{ dorme: dormem, feliz: curou, testa: curou ? 0 : 0.7, boca: curou ? 0 : 0.15, olhar: 1 }} /></g>
          <path d={`M${X.maca - 60},${CHAO - 64} Q${X.maca - 66},${CHAO - 92} ${X.maca - 36},${CHAO - 88} L${X.maca + 120},${CHAO - 78} Q${X.maca + 134},${CHAO - 72} ${X.maca + 128},${CHAO - 58} Z`} fill={curou ? "#86efac" : "#93c5fd"} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          <path d={`M${X.maca - 40},${CHAO - 82} q30,8 60,2 t60,4`} fill="none" stroke="#000" strokeOpacity={0.18} strokeWidth={3} />
          <rect x={X.maca - 135} y={CHAO - 62} width={270} height={14} rx={5} fill="#8b5a2b" stroke={LINHA} strokeWidth={3} />
          {[-122, 122].map((d) => <path key={d} d={`M${X.maca + d},${CHAO - 48} v40 q0,8 ${d < 0 ? 8 : -8},8`} stroke={LINHA} strokeWidth={7} fill="none" strokeLinecap="round" />)}
          <path d={`M${X.maca - 140},${CHAO - 62} Q${X.maca - 150},${CHAO - 110} ${X.maca - 118},${CHAO - 112}`} fill="none" stroke="#8b5a2b" strokeWidth={9} strokeLinecap="round" />
          {/* plaquinha de mal-estar */}
          <g transform={`translate(${X.maca + 40} ${CHAO - 150})`}>
            <rect x={-72} y={-20} width={144} height={40} rx={8} fill={curou ? "#dcfce7" : "#fee2e2"} stroke={LINHA} strokeWidth={2.6} />
            <text x={0} y={-4} textAnchor="middle" fontFamily={SANS} fontSize={14} fontWeight={900} fill={LINHA}>{pac}</text>
            <text x={0} y={13} textAnchor="middle" fontFamily={PX} fontSize={7} fill={curou ? "#15803d" : "#b91c1c"}>{curou ? "MELHORANDO" : mal ? `${milhar(mal)} PTS DE PROBLEMA` : "NA MACA"}</text>
            {!curou && !dormem ? <path d={`M-64,36 h20 l6,${-8 - pulso * 6} l6,${16 + pulso * 4} l6,-8 h20`} fill="none" stroke="#dc2626" strokeWidth={2.4} strokeLinejoin="round" /> : null}
          </g>
        </g>
      ) : null}

      {/* os três */}
      {(["asclepio", "palamedes", "mentor"] as Etapa[]).map((e) => <ellipse key={e} cx={X[e]} cy={CHAO + 2} rx={vez === e ? 70 : 46} ry={vez === e ? 11 : 7} fill={vez === e ? COR[e] : "#000"} opacity={vez === e ? 0.35 : 0.15} />)}
      <g transform={`translate(${X.asclepio} ${CHAO}) scale(${-ESC} ${ESC})`}>
        <Heroi f={f} tr={TRAJE.asclepio} a={A} naMao={<Cajado f={f} dorme={dormem} />} />
      </g>
      <g transform={`translate(${X.palamedes} ${CHAO}) scale(${ESC})`}>
        <Heroi f={f + 30} tr={TRAJE.palamedes} a={P} naMao={<g transform="translate(0 6)"><Balanca f={f} inclina={inclina} n={vez === "palamedes" || t >= T.b1 ? regras : 0} brilho={!recusa && c.desfecho !== "erro" && t >= T.b1 - 40 && t < T.c1 ? 1 : 0} cor="#16a34a" /></g>} />
      </g>
      <g transform={`translate(${X.mentor} ${CHAO}) scale(${ESC})`}>
        <Heroi f={f + 60} tr={TRAJE.mentor} a={M} naMao={<g transform="rotate(-30)"><path d="M0,0 L-6,-40 Q4,-52 8,-38 Z" fill="#fff" stroke={LINHA} strokeWidth={2.4} /><line x1={0} y1={0} x2={2} y2={10} stroke={LINHA} strokeWidth={2.5} /></g>} />
      </g>
      <Atril linhas={escreve * nLinhas} n={nLinhas} some={voa > 0 ? 1 : 0} />
      {dormem ? <g><Zzz f={f} x={X.asclepio + 30} y={150} /><Zzz f={f + 20} x={X.palamedes + 34} y={150} /><Zzz f={f + 45} x={X.mentor + 34} y={150} /><Zzz f={f + 60} x={X.maca - 60} y={190} /></g> : null}
      {(["asclepio", "palamedes", "mentor"] as Etapa[]).map((e) => <Nome key={e} e={e} vez={vez === e} f={f} />)}

      {/* Asclépio tira as provas do paciente; elas esperam ao lado dele */}
      {t >= 0 && t < T.b1 ? provas.map((p, k) => {
        const em = (vivo ? T.a0 + ((k * 30) % dur.asclepio) : T.a0 + 14 + k * 26);
        const kk = vivo ? ((t - em + dur.asclepio) % dur.asclepio) / 40 : (t - em) / 40;
        const sai = fase(t, T.b0 + k * 14, T.b0 + k * 14 + 36);
        if (sai >= 1) return null;
        return sai > 0
          ? <Ficha key={k} texto={p} a={pilha(k)} b={{ x: X.palamedes - 52, y: CHAO - 120 }} k={sai} cor="#d97706" fundo="#fef3c7" />
          : <Ficha key={k} texto={p} a={{ x: cabPac.x + 40, y: cabPac.y }} b={pilha(k)} k={Math.min(1, kk)} cor="#dc2626" fundo="#fee2e2" />;
      }) : null}

      {/* o selo de Palamedes */}
      {c.modo === "replay" && t >= T.b1 - 36 ? <Selo texto={recusa ? "RECUSADO" : "CONFIRMADO"} cor={recusa ? "#b91c1c" : "#16a34a"} t={t - (T.b1 - 36)} x={X.palamedes} y={150} tam={12} giro={-8} /> : null}

      {/* o manual novo voa até a maca */}
      {voa > 0 && voa < 1 ? <Rolo x={entre(X.atril, X.maca + 20, suave(voa))} y={entre(CHAO - 120, CHAO - 120, voa) - Math.sin(voa * Math.PI) * 150} giro={voa * 720} /> : null}
      {voa >= 1 && t < T.d0 + 75 ? Array.from({ length: 12 }, (_, k) => { const a = (k / 12) * Math.PI * 2, d = freia(fase(t, T.d0 + 55, T.d0 + 75)); return <circle key={k} cx={X.maca + 20 + Math.cos(a) * d * 90} cy={CHAO - 120 + Math.sin(a) * d * 60} r={5 * (1 - d)} fill="#4ade80" />; }) : null}
      {des && c.desfecho !== "recusada" && t >= (c.desfecho === "erro" ? para - 40 : T.d0 + 62) ? (
        <Selo texto={des.texto} cor={des.cor} t={t - (c.desfecho === "erro" ? para - 40 : T.d0 + 62)} x={c.desfecho === "erro" ? X[c.etapaErro ?? "asclepio"] : X.maca + 40} y={c.desfecho === "erro" ? 150 : CHAO - 200} tam={12} giro={-6} />
      ) : null}

      <Legenda quem={quem} cor={cor} texto={texto} t={tLeg} x={40} largura={1200} />
    </svg>
  );
};

