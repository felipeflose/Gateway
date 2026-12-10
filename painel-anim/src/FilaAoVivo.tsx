import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Carimbo, FraseCursor } from "../vendor/anim";
import { hash, safe } from "../vendor/util";
import { Txt, type Ctx, type Pincel } from "../vendor/styles/fabrica";
import { P as recortePapel, recortePapel as recortePapelDef } from "../vendor/styles/recortePapel";
import { P as massinha, massinha as massinhaDef } from "../vendor/styles/massinha";
import { P as blocos, blocos as blocosDef } from "../vendor/styles/blocos";
import { P as anime90, anime90 as anime90Def } from "../vendor/styles/anime90";
import { P as cartazAntigo, cartazAntigo as cartazAntigoDef } from "../vendor/styles/cartazAntigo";
import { P as maquete, maquete as maqueteDef } from "../vendor/styles/maquete";
import { P as animacao3d, animacao3d as animacao3dDef } from "../vendor/styles/animacao3d";
import type { Tema } from "../vendor/types";
import { perfil, tamanhoPorParams } from "./avatares";
import { montar } from "./corpos";
import { Cerbero } from "./cerbero";
import { PeleDefs, pele, peleJanela } from "./pele";
import { ATUACOES, CENA_H, CENA_W, Reacao, pareceCodigo, type Vivo } from "./atores";

// "Fila ao Vivo": o Agente da Fila do Gateway desenhado com o Pincel de um estilo da skill video-design-estilos.
// Tudo é função do frame do Player + horários (ms) que o painel passa nas props, então a cena é viva e contínua.

export const ESTILOS: Record<string, { P: Pincel; tema: Tema; nome: string }> = {
  "recorte-papel": { P: recortePapel, tema: recortePapelDef.tema, nome: recortePapelDef.nome },
  massinha: { P: massinha, tema: massinhaDef.tema, nome: massinhaDef.nome },
  blocos: { P: blocos, tema: blocosDef.tema, nome: blocosDef.nome },
  "anime-90": { P: anime90, tema: anime90Def.tema, nome: anime90Def.nome },
  "cartaz-antigo": { P: cartazAntigo, tema: cartazAntigoDef.tema, nome: cartazAntigoDef.nome },
  maquete: { P: maquete, tema: maqueteDef.tema, nome: maqueteDef.nome },
  "animacao-3d": { P: animacao3d, tema: animacao3dDef.tema, nome: animacao3dDef.nome },
};

export type Fase = "fila" | "maquina" | "saida" | "cai";
export type Cartao = {
  id: string; app: string; model: string; acao: string; titulo: string; prio: number;
  fase: Fase; slot: number; deSlot: number; tMov: number; tEntra: number; tFase: number; ok?: boolean; vip?: number;
  n?: number;                        // tarefas do mesmo modelo esperando (um bonequinho só, com "×N")
  pend?: boolean;                    // a tarefa já acabou (ok?), mas ele ainda está entrando na oficina
};
export type PropsFila = {
  t0: number; estilo: string; cartoes: Cartao[];
  placa: "SIGA" | "AGUARDE" | "PARE" | "LIVRE"; tPlaca: number;
  cancelaAberta: boolean; tCancela: number;
  frase: string; tFrase: number; feed: string[];
  pose: "normal" | "oculos" | "feliz" | "dormindo" | "susto"; tPose: number;
  segundos: { base: number; desde: number; on: boolean };
  maquinaModelo: string;
  vivo?: Vivo;
  // download de modelo pelo Gateway: o modelo "cai de paraquedas" até a fila (pedido do Felipe, 02/12/2026)
  // vários downloads ao mesmo tempo: um paraquedas para cada (03/12/2026)
  paraquedas?: Paraquedas[];
  mais?: number;                     // quantos esperam além dos MAX_FILA desenhados
};
export type Paraquedas = { model: string; pct: number; gb?: number | null; t: number; fim?: number; ok?: boolean };
export const MAX_FILA = 8;           // cartões desenhados na fila; o resto vira "+N"


export const W = 1280, H = 620;
const FPS = 30;
const CW = 168, CH = 96;            // cartão da fila
const PISO = 498;                    // linha do chão
const GATE = 548;                    // x da cancela
const MAQ = { x: 968, y: 282, w: 452, h: 384 };
const SAIDA = 1236;

const ACOES: Record<string, { g: string; v: string }> = {
  julgar: { g: "JULGANDO", v: "julgar" }, escrever: { g: "ESCREVENDO", v: "escrever" }, vetorizar: { g: "VETORIZANDO", v: "vetorizar" },
  diagnosticar: { g: "DIAGNOSTICANDO", v: "diagnosticar" }, narrar: { g: "NARRANDO", v: "narrar" }, resumir: { g: "RESUMINDO", v: "resumir" },
  fazer_prova: { g: "FAZENDO PROVA", v: "fazer a prova" }, jogar: { g: "JOGANDO", v: "jogar" }, dirigir: { g: "DIRIGINDO", v: "dirigir" },
  conversar: { g: "CONVERSANDO", v: "conversar" }, traduzir: { g: "TRADUZINDO", v: "traduzir" }, classificar: { g: "CLASSIFICANDO", v: "classificar" },
  analisar: { g: "ANALISANDO", v: "analisar" }, pensar: { g: "PENSANDO", v: "pensar" }, programar: { g: "PROGRAMANDO", v: "programar" },
};
export const verbo = (a: string) => (ACOES[a] ?? ACOES.pensar).v;
export const gerundio = (a: string) => (ACOES[a] ?? ACOES.pensar).g.toLowerCase();

const molaEntre = (fr: number, de: number, ate: number, damping = 13) => {
  const p = spring({ frame: Math.max(0, fr), fps: FPS, config: { damping, stiffness: 150, mass: 0.9 } });
  return de + (ate - de) * p;
};
const X0 = GATE - 26 - CW / 2, XMIN = CW / 2 + 8;   // 1º da fila (na cancela) e o mais à esquerda que cabe na tela
// espaço entre cartões: sobrando lugar, um ao lado do outro; com muitos, eles se encavalam para todos caberem
const espaco = (n: number) => (n <= 1 ? CW + 16 : Math.min(CW + 16, (X0 - XMIN) / (n - 1)));

// ---------------- a passagem pelo Cérbero (quadros desde que a tarefa entrou na máquina) ----------------
// Como no mito, ninguém passa por ele acordado: chega na cancela, joga um bolinho de mel, as três cabeças comem e
// dormem embaladas pela cantiga, e ele atravessa na ponta dos pés até a porta da máquina. Depois o Cérbero acorda.
// oficina do Ollama (no lugar do antigo quadro da máquina): paredes, janela com o palco e as duas portas
const OFI = { L: MAQ.x - MAQ.w / 2 + 6, R: MAQ.x + MAQ.w / 2 - 6, topo: 150, portaE: MAQ.x - MAQ.w / 2 + 38, portaS: MAQ.x + MAQ.w / 2 - 38,
  janela: { x: MAQ.x - MAQ.w / 2 + 78, y: 196, esc: 0.69 } };
const ESPETO_OURO = "#f2c94c";
const PASSE = { chega: 14, joga: 16, come: 26, dorme: 32, passa: 44, porta: 80, acorda: 96, xEspera: GATE - 34, xPorta: MAQ.x - MAQ.w / 2 + 38 };
// tempo mínimo na fase "máquina": passar pelo Cérbero, entrar pela porta e trabalhar ~1 s lá dentro
export const ENTRAR_MS = ((PASSE.porta + 12) / FPS) * 1000 + 1000;

// Cada espécie nina o Cérbero do seu jeito: uns tocam (como Orfeu, com a lira), outros levam o bolinho de mel (Sibila).
export type Ninar = "bolinho" | "lira" | "flauta" | "violao" | "tambor" | "xilofone" | "teclado" | "sino" | "canto";
export const NINAR_NOME: Record<Ninar, string> = {
  bolinho: "dá um bolinho de mel ao Cérbero", lira: "toca lira para o Cérbero", flauta: "toca flauta de pã para o Cérbero",
  violao: "toca violão para o Cérbero", tambor: "toca um tambor de ninar para o Cérbero", xilofone: "toca xilofone para o Cérbero",
  teclado: "toca teclado para o Cérbero", sino: "toca um sininho para o Cérbero", canto: "canta para o Cérbero",
};
export const ninarDe = (model: string): Ninar => {
  const p = perfil(model);
  if (p.var === "granito") return "tambor";
  if (p.var === "falcao" || p.var === "gota") return "bolinho";
  if (p.var === "golfinho" || p.var === "orca" || p.var === "baleia") return "canto";
  return ({ sabio: "lira", fantasma: "lira", ovelha: "flauta", arvore: "flauta", gato: "violao", dragao: "tambor", cristal: "xilofone",
    mergulhador: "xilofone", bibliotecario: "lira", robo: "teclado", pintinho: "bolinho", cetaceo: "canto" } as Record<string, Ninar>)[p.arq] ?? "sino";
};
const NOTA_COR: Record<Ninar, string> = { bolinho: "#6b5bd6", lira: "#c9962a", flauta: "#3f9b5a", violao: "#c2562e", tambor: "#b3132b", xilofone: "#2f7fd0", teclado: "#8a2be2", sino: "#d4a017", canto: "#2a6fb0" };
// mãos e o instrumento (coordenadas do corpo: pés em 0,0) para quem está tocando; k = quadros desde que começou
const tocando = (n: Ninar, k: number): Tique => {
  const s = Math.sin;
  switch (n) {
    case "lira": return { maoE: { x: -34, y: -112 }, maoD: { x: 16, y: -112 + s(k / 2) * 10 }, olhos: "fechados", boca: 0.2,
      extra: <g transform="translate(-14 -112)"><path d="M-22,-34 Q-30,10 -10,22 L10,22 Q30,10 22,-34" fill="none" stroke="#c9962a" strokeWidth={6} strokeLinecap="round" />
        <line x1={-24} y1={-26} x2={24} y2={-26} stroke="#8a5a10" strokeWidth={5} strokeLinecap="round" />
        {[-9, -3, 3, 9].map((x) => <line key={x} x1={x} y1={-26} x2={x * 0.9} y2={20} stroke="#fff3c4" strokeWidth={1.6} />)}</g> };
    case "flauta": return { maoE: { x: -18, y: -118 }, maoD: { x: 22, y: -118 }, olhos: "fechados", boca: 0, rot: s(k / 5) * 3,
      extra: <g transform={`translate(${s(k / 4) * 6 + 2} -132)`}>{[0, 1, 2, 3, 4, 5].map((j) => <rect key={j} x={-24 + j * 8} y={0} width={7} height={34 - j * 4} rx={2} fill={j % 2 ? "#c98a3a" : "#e0b060"} stroke="#5a3210" strokeWidth={1.5} />)}
        <rect x={-25} y={10} width={50} height={5} fill="#8a5a10" /></g> };
    case "violao": return { maoE: { x: -54, y: -116 }, maoD: { x: 12, y: -84 + s(k / 1.6) * 9 }, olhos: "fechados", boca: 0.3,
      extra: <g transform="rotate(-28 -10 -84)"><rect x={-74} y={-90} width={56} height={10} rx={3} fill="#6b3a1a" stroke="#2a160a" strokeWidth={2} />
        <ellipse cx={-6} cy={-85} rx={22} ry={18} fill="#d9883a" stroke="#5a2a10" strokeWidth={2.5} /><circle cx={-6} cy={-85} r={6} fill="#2a160a" />
        {[-88, -85, -82].map((y) => <line key={y} x1={-74} y1={y} x2={10} y2={y} stroke="#fff3c4" strokeWidth={1} />)}</g> };
    case "tambor": { const bate = Math.floor(k / 7) % 2;
      return { maoD: { x: 22, y: bate ? -64 : -92 }, maoE: { x: -22, y: bate ? -92 : -64 }, olhos: "fechados", boca: 0.2,
        extra: <g><rect x={-30} y={-62} width={60} height={50} rx={6} fill="#b3132b" stroke="#3a0610" strokeWidth={3} />
          <ellipse cx={0} cy={-62} rx={30} ry={9} fill="#f4e6c8" stroke="#3a0610" strokeWidth={3} />
          {[-18, 0, 18].map((x) => <line key={x} x1={x - 8} y1={-52} x2={x + 8} y2={-20} stroke="#f2c94c" strokeWidth={2} />)}</g> }; }
    case "xilofone": { const j = Math.floor(k / 6) % 5;
      return { maoD: { x: -20 + j * 12, y: -66 - (k % 6 < 3 ? 8 : 0) }, maoE: { x: 20 - j * 10, y: -66 - (k % 6 >= 3 ? 8 : 0) }, olhos: "foco", boca: 0.2,
        extra: <g>{[0, 1, 2, 3, 4].map((b) => <rect key={b} x={-40 + b * 16} y={-64 + b * 2} width={13} height={34 - b * 4} rx={3} fill={["#e4572e", "#f2a541", "#f2c94c", "#43b04a", "#2f7fd0"][b]} stroke="#222" strokeWidth={1.5} opacity={b === j ? 1 : 0.8} />)}
          <rect x={-44} y={-40} width={84} height={5} fill="#5a3a1e" /></g> }; }
    case "teclado": return { maoD: { x: 26 + s(k / 2) * 8, y: -82 }, maoE: { x: -26 - s(k / 2.4) * 8, y: -90 }, olhos: "foco", boca: 0.4,
      extra: <g transform="rotate(-12 0 -86)"><rect x={-48} y={-96} width={96} height={22} rx={5} fill="#2a2a2e" stroke="#111" strokeWidth={2} />
        {Array.from({ length: 9 }, (_, b) => <rect key={b} x={-44 + b * 10} y={-92} width={8} height={14} fill={(k / 3 + b) % 9 < 1 ? "#8ad4ff" : "#fff"} />)}</g> };
    case "sino": return { maoD: { x: 44, y: -176 }, olhos: "fechados", boca: 0.3,
      extra: <g transform={`translate(50 -176) rotate(${s(k / 3) * 25})`}><path d="M-12,22 Q-12,0 0,0 Q12,0 12,22 L15,26 L-15,26 Z" fill="#f2c94c" stroke="#7a5a10" strokeWidth={2} /><circle cy={29} r={3.5} fill="#7a5a10" /></g> };
    case "canto": return { maoD: { x: 18, y: -100 }, maoE: { x: -18, y: -100 }, olhos: "fechados", boca: 0.5 + Math.abs(s(k / 6)) * 0.5 };
    default: return {};
  }
};

// ---------------- o tique de cada espécie enquanto espera na fila ----------------
// k = quadro dentro do ciclo de 170 (o tique roda nos primeiros ~50; no resto, parado balançando os braços).
// Coordenadas do corpo do montar (pés em 0,0; cabeça em ~-190). extra = efeito desenhado junto (fogo, livro, folhas…).
type Tique = { maoD?: { x: number; y: number }; maoE?: { x: number; y: number }; pulo?: number; rot?: number; boca?: number; olhos?: "abertos" | "fechados" | "foco" | "susto"; extra?: React.ReactNode };
const tique = (p: ReturnType<typeof perfil>, k: number, g: number): Tique | undefined => {
  const on = k < 50, s = Math.sin, PI = Math.PI;
  switch (p.arq) {
    case "ovelha":   // lhama: rumina sempre e dá dois pinotes
      return { boca: 0.1 + 0.15 * Math.abs(s(g / 3)), pulo: k < 30 ? -Math.abs(s((k / 30) * PI * 2)) * 26 : 0 };
    case "gato":     // gato: lambe a pata
      return on ? { maoD: { x: 16, y: -128 + s(k / 2) * 5 }, olhos: "fechados", boca: k % 8 < 4 ? 0.35 : 0 } : undefined;
    case "cetaceo":
      if (p.var === "golfinho") return k < 36 ? { pulo: -s((k / 36) * PI) * 70, rot: (k / 36) * 360 } : undefined;   // cambalhota
      if (p.var === "orca") return on ? { maoD: { x: 70, y: -200 + s(k / 2.5) * 22 }, boca: 0.5 } : undefined;          // dá tchau
      return on ? { maoD: { x: 22, y: -70 + (k % 10 < 5 ? -8 : 4) }, maoE: { x: -22, y: -70 + (k % 10 < 5 ? 4 : -8) }, boca: 0.4 } : undefined;  // baleia: batuca a barriga
    case "cristal":
      if (p.var === "granito") return on ? { maoD: { x: 50, y: k < 25 ? -170 : -40 }, maoE: { x: -50, y: k < 25 ? -170 : -40 }, pulo: k >= 25 && k < 31 ? 6 : 0,
        extra: k >= 25 && k < 45 ? [-1, 1].map((d) => <circle key={d} cx={d * (50 + (k - 25) * 3)} cy={-6} r={12 - (k - 25) / 2} fill="#9a948a" opacity={0.6} />) : null } : undefined;   // pisão
      return on ? { maoD: { x: 14, y: -92 }, maoE: { x: -14, y: -92 }, olhos: "foco",
        extra: <circle cx={0} cy={-92} r={14 + s(k / 3) * 6} fill="#bff4ff" opacity={0.55} /> } : undefined;   // carrega a gema
    case "sabio":
      if (p.var === "falcao") return on ? { maoD: { x: 74, y: -130 + s(k / 1.6) * 50 }, maoE: { x: -74, y: -130 + s(k / 1.6) * 50 }, pulo: -Math.abs(s(k / 3.2)) * 10 } : undefined;   // bate as asas
      return on ? { maoD: { x: 20, y: -136 }, olhos: "foco" } : undefined;   // coruja: ajeita os óculos
    case "dragao":   // cospe uma labareda
      return k < 34 ? { boca: 0.9, olhos: "fechados", extra: <g>{[0, 1, 2, 3].map((j) => { const d = (k - j * 4) * 4; return d > 0 && d < 110 ? <circle key={j} cx={44 + d} cy={-126 - j * 3} r={6 + d / 10} fill={j % 2 ? "#ffd84a" : "#ff6a1a"} opacity={1 - d / 110} /> : null; })}</g> } : undefined;
    case "mergulhador":   // polvo arquivista: faz malabarismo com as fichas que está guardando
      return on ? { maoD: { x: 58, y: -150 + s(k / 3) * 30 }, maoE: { x: -58, y: -150 - s(k / 3) * 30 }, olhos: "foco",
        extra: <g>{[0, 1, 2].map((j) => { const a = k / 6 + (j * PI * 2) / 3; return <rect key={j} x={Math.cos(a) * 52 - 9} y={-236 + Math.sin(a) * 16 - 6} width={18} height={12} rx={2} fill={["#f2c94c", "#ff7a59", "#7fd0ff"][j]} stroke="#222" strokeWidth={2} />; })}</g> } : undefined;
    case "bibliotecario":   // lê um livrinho
      return on ? { maoD: { x: 22, y: -96 }, maoE: { x: -22, y: -96 }, olhos: "foco",
        extra: <g transform={`translate(0 -100) rotate(${s(k / 6) * 3})`}><path d="M-24,-14 L0,-10 L24,-14 L24,12 L0,16 L-24,12 Z" fill="#3a7ca5" stroke="#222" strokeWidth={2.5} /><line x1={0} y1={-10} x2={0} y2={16} stroke="#fff" strokeWidth={2} /></g> } : undefined;
    case "pintinho":   // pula na casca e pia
      return k < 40 ? { pulo: -Math.abs(s((k / 40) * PI * 3)) * 18, boca: 0.8,
        extra: k > 6 ? <text x={50} y={-170} fontFamily='"Press Start 2P", monospace' fontSize={22} fill="#f2873a" opacity={1 - k / 40}>piu!</text> : null } : undefined;
    case "fantasma":
      if (p.var === "gota") return k < 30 ? { pulo: k < 15 ? -k * 2 : -(30 - k) * 2, extra: k > 18 ? [-1, 1].map((d) => <circle key={d} cx={d * (40 + (k - 18) * 4)} cy={-10 - (k - 18) * 2} r={6} fill="#7fd0ff" opacity={1 - (k - 18) / 12} />) : null } : undefined;   // quica
      return on ? { maoD: { x: 52, y: -176 }, maoE: { x: -52, y: -176 }, boca: 0.9, olhos: "susto",
        extra: k < 30 ? <text x={0} y={-214} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={24} fill="#6b5bd6" opacity={1 - k / 30}>BU!</text> : null } : undefined;   // dá um susto
    case "arvore":   // chacoalha e caem folhas
      return on ? { rot: s(k / 2) * 6, extra: <g>{[0, 1, 2, 3].map((j) => <ellipse key={j} cx={-40 + j * 26 + s(k / 5 + j) * 10} cy={-170 + ((k * 3 + j * 25) % 170)} rx={6} ry={3} fill="#5aa844" transform={`rotate(${k * 6 + j * 40})`} opacity={0.85} />)}</g> } : undefined;
    default:   // robô: dança robótica
      return on ? { maoD: { x: 62, y: Math.floor(k / 10) % 2 ? -150 : -70 }, maoE: { x: -62, y: Math.floor(k / 10) % 2 ? -70 : -150 }, olhos: "foco", boca: 0.6 } : undefined;
  }
};

export const FilaAoVivo: React.FC<PropsFila> = (props) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const E = ESTILOS[props.estilo] ?? ESTILOS["recorte-papel"];
  const P = E.P, T = E.tema;
  const estiloId = props.estilo in ESTILOS ? props.estilo : "recorte-papel";
  const PELE = pele(estiloId), PELE_JANELA = peleJanela(estiloId);   // os personagens mudam junto com o estilo
  // widget ao vivo: relógio real (o frame do Player começa atrasado em relação ao t0 enquanto carrega)
  const agora = Math.max(props.t0 + (frame / fps) * 1000, Date.now());
  const desde = (ms: number) => Math.max(0, ((agora - ms) / 1000) * fps); // frames desde um horário
  const passo = P.passo ?? 1;
  const f = Math.floor(frame / passo) * passo;
  const { u } = safe(W, H, false);
  const ctx: Ctx = { frame, f, W, H, u, seed: 7, dur: 999999, vertical: false };
  const corTxt = (cor: string) => (typeof P.texto.fill === "string" ? P.texto.fill : P.texto.fill(cor));
  const corApp = (app: string) => P.cores[hash(app) % P.cores.length];
  const naFila = props.cartoes.filter((c) => c.fase === "fila").length;
  const esp = espaco(naFila + (props.mais ? 1 : 0));
  const posFila = (slot: number) => Math.max(XMIN, X0 - slot * esp);

  // ---------- quem está na fila: o bonequinho da espécie de cada modelo (não mais um cartão) ----------
  const SCF0 = 0.55, SCF = SCF0;                                  // escala do bonequinho de 7B (corpo ~190 de altura)
  const desenhaCartao = (c: Cartao, i: number) => {
    const tm = desde(c.tMov), tf = desde(c.tFase);
    const sai = (a: number[], b: number[]) => interpolate(tf, a, b, { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    let x: number, y = PISO, op = 1, rot = 0;
    if (c.fase === "fila") x = molaEntre(tm, c.deSlot < 0 ? -60 : posFila(c.deSlot), posFila(c.slot));
    // a vez dele: vai até a cancela, nina o Cérbero com um bolinho de mel e passa na ponta dos pés até a porta da máquina
    else if (c.fase === "maquina") { x = tm < PASSE.chega ? interpolate(tm, [0, PASSE.chega], [posFila(0), PASSE.xEspera]) : interpolate(tm, [PASSE.passa, PASSE.porta], [PASSE.xEspera, PASSE.xPorta], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
      op = interpolate(tm, [PASSE.porta, PASSE.porta + 12], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }); }
    // sai pelo outro lado da máquina comemorando (ou assustado, se falhou)
    else if (c.fase === "saida") { x = molaEntre(tm, MAQ.x + MAQ.w / 2 - 38, SAIDA, 14); op = sai([0, 8, 40, 60], [0, 1, 1, 0]); }
    else { x = posFila(c.slot); y = PISO + Math.pow(tf, 1.7) * 2; op = sai([0, 18], [1, 0]); rot = tf * 2.5; }   // cancelado: cai
    const maq = c.fase === "maquina";
    const ponta = maq && tm >= PASSE.passa && tm < PASSE.porta;      // na ponta dos pés: passinho curto e devagar
    const anda = maq ? tm < PASSE.chega || ponta : tm < 22 && c.fase !== "cai";
    const pulo = ponta ? -Math.abs(Math.sin(tm / 3.5)) * 5 : anda ? -Math.abs(Math.sin(tm / 2.5)) * 8 : 0;
    const te = desde(c.tEntra);
    const e = P.entra(Math.floor(te / passo) * passo, { ...ctx, w: CW, h: CH, i });
    const cor = corApp(c.app);
    const fim = c.fase === "saida", falhou = fim && c.ok === false;
    const g = frame + i * 7, bal = Math.sin(g / 9) * 6;
    const pf = perfil(c.model);
    const SCF = SCF0 * tamanhoPorParams(pf.params);                 // maior o modelo, maior o bonequinho
    // esperando parado na fila, cada espécie tem o seu tique (de tempos em tempos, fora de sincronia com os vizinhos)
    const t: Tique | undefined = c.fase === "fila" && !anda ? tique(pf, (frame + (hash(c.id) % 157)) % 170, g)
      : maq && tm >= PASSE.chega && tm < PASSE.porta ? (ninarDe(c.model) !== "bolinho" ? { ...tocando(ninarDe(c.model), tm - PASSE.chega), rot: ponta ? 4 : 0 }   // toca até entrar
        : tm < PASSE.dorme ? { maoD: { x: 50, y: interpolate(tm, [PASSE.chega, PASSE.chega + 4], [-60, -205], { extrapolateRight: "clamp" }) }, boca: 0.5 }   // joga o bolinho
        : { maoD: { x: 14, y: -128 }, maoE: { x: -54, y: -96 }, olhos: "foco" as const, boca: 0, rot: ponta ? 5 : 0 })                // "shhh…"
      : undefined;
    const B = montar({ p: pf, f: g, x: 0, chao: 0, pulo: pulo + (t?.pulo ?? 0),
      maoD: fim && !falhou ? { x: 66, y: -215 + Math.sin(g / 3) * 12 } : t?.maoD ?? { x: 42, y: -36 + bal },
      maoE: fim && !falhou ? { x: -66, y: -215 + Math.cos(g / 3) * 12 } : t?.maoE ?? { x: -42, y: -36 - bal },
      olhos: c.fase === "cai" || falhou ? "susto" : fim ? "fechados" : t?.olhos ?? "abertos", boca: fim && !falhou ? 0.8 : t?.boca ?? 0.15,
      olhar: { x: 400, y: -150 } });
    rot += t?.rot ?? 0;
    // plaquinha com a app em cima da cabeça; com a fila apertada só o primeiro leva a inteira, os outros uma bolinha
    // da cor da app com a prioridade (passando o mouse aparece tudo)
    const yTag = -190 * SCF - 22 + pulo * SCF;
    const curta = c.fase === "fila" && esp < 130 && c.slot > 0;
    const larg = Math.max(70, c.app.length * 11 + 44);
    const vip = c.vip ? desde(c.vip) : 999;
    return (
      <g key={c.id} opacity={op * e.op} transform={`translate(${x + e.tx} ${y + e.ty}) rotate(${rot + e.rot} 0 ${t?.rot ? -100 * SCF : 0}) scale(${e.sx} ${e.sy})`}>
        <title>{`${c.app} · ${c.model} · ${verbo(c.acao)}${c.titulo ? `: ${c.titulo}` : ""} · P${c.prio}`}</title>
        <ellipse cx={0} cy={0} rx={30 * SCF / SCF0} ry={5} fill="#000" opacity={0.16} />
        <g filter={PELE}><g transform={`scale(${SCF})`}>{B.costas}{B.corpo}{B.frente}{t?.extra}</g></g>
        {(c.n ?? 1) > 1 ? (
          <g transform={`translate(-62 -64)`}>{/* à esquerda: o da frente na fila cobre o lado direito */}
            <rect x={-4} y={-12} width={34} height={22} rx={8} fill={T.acento} stroke={T.texto} strokeWidth={2} />
            <text x={13} y={4} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={9} fill="#fff">{`×${c.n}`}</text>
          </g>
        ) : null}
        {curta ? (
          <g transform={`translate(0 ${yTag})`}>
            <circle r={13} fill={cor} stroke={T.texto} strokeWidth={2} />
            <text y={4} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={8} fill={corTxt(cor)}>P{c.prio}</text>
          </g>
        ) : <g transform={`translate(0 ${yTag})`}>
          <rect x={-larg / 2} y={-13} width={larg} height={26} rx={9} fill={cor} stroke={T.texto} strokeWidth={2} />
          <Txt P={P} x={-10} y={0} s={14} cor={corTxt(cor)}>{c.app}</Txt>
          <g transform={`translate(${larg / 2 - 15} 0)`}>
            <circle r={11} fill={T.acento} /><text y={4} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={8} fill="#fff">P{c.prio}</text>
          </g>
        </g>}
        {vip < 75 ? (
          <g transform={`translate(0 ${yTag - 34}) scale(${molaEntre(vip, 0.4, 1)})`} opacity={interpolate(vip, [55, 75], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}>
            <rect x={-82} y={-15} width={164} height={26} rx={6} fill={T.acento} />
            <text y={4} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={10} fill="#fff">PASSA NA FRENTE</text>
          </g>
        ) : null}
      </g>
    );
  };

  // ---------- cancela ----------
  const tc = desde(props.tCancela);
  const ang = props.cancelaAberta ? molaEntre(tc, 0, -80, 9) : molaEntre(tc, -80, 0, 10);
  const pare = props.placa === "PARE";

  // ---------- agente ----------
  const tp = desde(props.tPose);
  const pulo = props.pose === "feliz" ? -Math.abs(Math.sin(tp / 4)) * 18 * Math.max(0, 1 - tp / 45) : 0;
  const treme = props.pose === "susto" && tp < 18 ? Math.sin(tp * 2.4) * 6 : 0;
  const placaCor = { SIGA: "#43b04a", AGUARDE: "#f2a541", PARE: "#e4572e", LIVRE: "#8a867c" }[props.placa];
  const balanço = Math.sin(frame / 10) * 6;
  const tpl = desde(props.tPlaca);
  const placaEsc = molaEntre(tpl, 0.6, 1, 8);

  // ---------- máquina ----------
  // com tarefa rápida pode haver dois na fase "máquina" (um ainda entrando, outro já chamado): vale o mais recente
  const ativo = props.cartoes.filter((c) => c.fase === "maquina").sort((a, b) => a.tMov - b.tMov).slice(-1)[0];
  const seg = props.segundos.on ? Math.max(0, props.segundos.base + (agora - props.segundos.desde) / 1000) : 0;
  const lembranca = !ativo ? props.cartoes.filter((c) => c.fase === "saida" && desde(c.tFase) < 70).slice(-1)[0] : undefined;
  const engr = ativo ? frame * 4 : 0;

  // saída: carimbos (HTML do kit)
  const saindo = props.cartoes.filter((c) => c.fase === "saida");

  // ---------- passagem pelo Cérbero ----------
  const passando = props.cartoes.filter((c) => c.fase === "maquina" && desde(c.tMov) < PASSE.acorda).sort((a, b) => a.tMov - b.tMov).slice(-1)[0];
  const tn = passando ? desde(passando.tMov) : -1;
  const modo: Ninar = passando ? ninarDe(passando.model) : "bolinho";
  // com bolinho ele come (feliz) e dorme; com música ele escuta e vai pegando no sono
  const poseCerb: PropsFila["pose"] = tn < 0 ? props.pose : tn >= PASSE.dorme ? "dormindo" : modo === "bolinho" && tn >= PASSE.come ? "feliz" : "normal";
  const BOCA = { x: GATE + 104, y: PISO - 108 };                     // boca da cabeça do meio do Cérbero
  const desenhaNinar = () => {
    if (tn < 0) return null;
    const mao = { x: PASSE.xEspera + 50 * SCF, y: PISO - 205 * SCF };
    const voo = interpolate(tn, [PASSE.joga, PASSE.come], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const xPasso = interpolate(tn, [PASSE.passa, PASSE.porta], [PASSE.xEspera, PASSE.xPorta], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return (
      <g>
        {modo === "bolinho" && tn >= PASSE.joga && tn < PASSE.come ? (
          <g transform={`translate(${mao.x + (BOCA.x - mao.x) * voo} ${mao.y + (BOCA.y - mao.y) * voo - Math.sin(voo * Math.PI) * 70}) rotate(${voo * 540})`}>
            <rect x={-13} y={-9} width={26} height={18} rx={7} fill="#c98a3a" stroke="#5a3210" strokeWidth={2.5} />
            <path d="M-12,-3 q4,6 8,0 q4,7 8,0 q4,6 8,0" fill="none" stroke="#ffd04a" strokeWidth={4} strokeLinecap="round" />
          </g>
        ) : null}
        {modo === "bolinho" && tn >= PASSE.come && tn < PASSE.come + 14 ? [0, 1, 2, 3].map((k) => <circle key={k} cx={BOCA.x - 12 + k * 8} cy={BOCA.y + 6 + (tn - PASSE.come) * (1 + k * 0.4)} r={2.5} fill="#c98a3a" opacity={1 - (tn - PASSE.come) / 14} />) : null}
        {/* cantiga de ninar saindo de quem passa */}
        {tn >= (modo === "bolinho" ? PASSE.come : PASSE.chega) && tn < PASSE.porta ? [0, 1, 2, 3].map((k) => {
          const z = (tn * 1.5 + k * 12) % 48;
          // as notas vão na direção das cabeças do Cérbero
          return <text key={k} x={xPasso + 20 + z * 1.4 + Math.sin(z / 6) * 6} y={PISO - 100 - z * 0.9} fontFamily="serif" fontSize={(modo === "canto" ? 26 : 20) + (k % 2) * 3} fill={NOTA_COR[modo]} opacity={Math.sin((z / 48) * Math.PI)}>{modo === "tambor" ? (k % 2 ? "tum" : "♩") : modo === "sino" ? (k % 2 ? "dim" : "♪") : k % 2 ? "♫" : "♪"}</text>;
        }) : null}
      </g>
    );
  };

  // ---------- paraquedas: cada modelo baixando cai até o fim da fila ----------
  const pqs = props.paraquedas ?? [];
  const escPq = pqs.length > 1 ? Math.min(0.7, 2.1 / pqs.length) : 1;   // vários ao mesmo tempo: menores, todos no céu
  const desenhaParaquedas = (pq: Paraquedas, k: number) => {
    const pouso = pq.fim ? desde(pq.fim) : -1;                    // frames desde que pousou
    const xFim = posFila(naFila);
    // no ar, cada um na sua faixa do céu entre a borda e a máquina; ao pousar vai para o fim da fila
    const xAr = pqs.length === 1 ? xFim : 130 + (k * (MAQ.x - MAQ.w / 2 - 260)) / (pqs.length - 1);
    // um só entra de cima da tela; vários começam com a vela (e o %) à vista, um mais alto e o outro mais baixo
    // (y = pés do bonequinho)
    const yChao = PISO - 2, yTopo = pqs.length === 1 ? -40 : 290 * escPq + 20 + (k % 2) * 35;
    const alvoY = yTopo + (yChao - yTopo) * Math.min(1, Math.max(0, pq.pct / 100));
    const y = pouso >= 0 ? molaEntre(pouso, alvoY, yChao, 8) : alvoY + Math.sin(frame / 18 + k) * 6;
    const x = pouso >= 0 ? molaEntre(pouso, xAr, xFim, 12) : xAr + Math.sin(frame / 27 + k * 2) * 22 * escPq;
    const fecha = pouso >= 0 ? interpolate(pouso, [0, 18], [1, 0], { extrapolateRight: "clamp" }) : 1;   // a vela recolhe
    const some = pouso >= 0 ? interpolate(pouso, [55, 80], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
    const ginga = pouso >= 0 ? 0 : Math.sin(frame / 18 + k) * 7;
    const cor2 = T.acento;
    // o próprio bonequinho da espécie (o mesmo que trabalha na máquina), pendurado nas cordas; ao pousar, comemora
    const no = pouso >= 0, SC = 0.62 * tamanhoPorParams(perfil(pq.model).params);
    const B = montar({ p: perfil(pq.model), f: frame, x: 0, chao: 0,
      maoD: no ? { x: 70, y: -215 + Math.sin(frame / 3) * 12 } : { x: 44, y: -232 },
      maoE: no ? { x: -70, y: -215 + Math.cos(frame / 3) * 12 } : { x: -44, y: -232 },
      olhos: no ? "fechados" : "foco", boca: no ? 0.8 : 0.2, olhar: { x: 0, y: 200 },
      pulo: no ? -Math.abs(Math.sin(pouso / 4)) * 14 * Math.max(0, 1 - pouso / 45) : 0 });
    const nome = pq.model.length > 18 ? pq.model.slice(0, 17) + "…" : pq.model;
    return (
      <g key={`pq${pq.model}`} opacity={some} transform={`translate(${x} ${y}) rotate(${ginga}) scale(${escPq})`}>
        {/* vela (gomos alternados) e cordas */}
        <g transform={`translate(0 ${-236 * SC - 92}) scale(1 ${fecha})`} opacity={0.4 + 0.6 * fecha}>
          {Array.from({ length: 6 }, (_, k) => {
            const a0 = Math.PI + (k * Math.PI) / 6, a1 = Math.PI + ((k + 1) * Math.PI) / 6, R = 118;
            return <path key={k} d={`M0 22 L${R * Math.cos(a0)} ${R * Math.sin(a0) * 0.62 + 22} A${R} ${R * 0.62} 0 0 1 ${R * Math.cos(a1)} ${R * Math.sin(a1) * 0.62 + 22} Z`}
              fill={k % 2 ? cor2 : "#fffaf2"} stroke={T.texto} strokeWidth={2.5} />;
          })}
          {[-110, -55, 0, 55, 110].map((cx, k) => <line key={k} x1={cx} y1={24} x2={cx * 0.28} y2={92} stroke={T.texto} strokeWidth={1.6} opacity={0.75} />)}
          <rect x={-46} y={-30} width={92} height={24} rx={8} fill={T.painelBg} stroke={T.texto} strokeWidth={2} />
          <text y={-12} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={11} fill={T.painelTexto}>{`${Math.floor(pq.pct)}%`}</text>
        </g>
        {/* bonequinho do modelo (no lugar do caixote) e a plaquinha com nome e tamanho embaixo dos pés */}
        {no ? <ellipse cx={0} cy={0} rx={36} ry={6} fill="#000" opacity={0.18} /> : null}
        <g filter={PELE}><g transform={`scale(${SC})`}>{B.costas}{B.corpo}{B.frente}</g></g>
        <g transform="translate(0 22)">
          <rect x={-74} y={-13} width={148} height={pq.gb ? 36 : 22} rx={7} fill={T.painelBg} stroke={T.texto} strokeWidth={2} opacity={0.92} />
          <text y={2} textAnchor="middle" fontFamily='"JetBrains Mono", monospace' fontSize={12} fill={T.painelTexto}>{no ? `${nome} pousou!` : nome}</text>
          {pq.gb ? <text y={17} textAnchor="middle" fontFamily='"JetBrains Mono", monospace' fontSize={11} fill={T.painelTexto} opacity={0.8}>{`${pq.gb.toFixed(1)} GB`}</text> : null}
        </g>
        {/* poeira do pouso */}
        {pouso >= 0 && pouso < 30 ? [-1, 1].map((d) => <circle key={d} cx={d * (40 + pouso * 2)} cy={-4} r={10 - pouso / 3} fill={T.texto} opacity={0.25} />) : null}
      </g>
    );
  };

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
        <defs>{P.defs?.(ctx)}</defs>
        <PeleDefs />
        {P.fundo(ctx)}
        {/* chão */}
        <rect x={0} y={PISO} width={W} height={10} fill={T.texto} opacity={0.18} />
        {Array.from({ length: 34 }, (_, k) => <rect key={k} x={((k * 40 - (ativo || props.cartoes.length ? frame * 1.5 : 0)) % (W + 40) + W + 40) % (W + 40) - 40} y={PISO + 3} width={20} height={4} fill={T.texto} opacity={0.35} />)}
        {/* oficina do Ollama: para onde vai quem passou pelo Cérbero (entra pela porta da esquerda, sai pela da direita) */}
        {(() => {
          const L = OFI.L, R = OFI.R, TOPO = OFI.topo, parede = P.cores[1 % P.cores.length];
          const J = { x: OFI.janela.x, y: OFI.janela.y, w: CENA_W * OFI.janela.esc, h: CENA_H * OFI.janela.esc };
          // só aparece trabalhando na janela depois de entrar pela porta (antes ainda está passando pelo Cérbero)
          const dentro = props.cartoes.filter((c) => c.fase === "maquina" && desde(c.tMov) > PASSE.porta + 6).sort((a, b) => a.tMov - b.tMov).slice(-1)[0];
          const aberta = dentro || lembranca;                                  // cortinas abertas: tem alguém trabalhando
          // se o que ele está gerando é código, vai para o PC programar (mesmo que a tarefa tenha vindo como escrever/pensar)
          const vivoDele = dentro && props.vivo && props.vivo.task_id === dentro.id ? props.vivo : undefined;
          const cena = dentro && (dentro.acao === "programar" || (["escrever", "pensar", "conversar", "resumir"].includes(dentro.acao) && pareceCodigo(vivoDele?.tail))) ? "programar" : dentro?.acao;
          const cort = aberta ? 0.07 : 0.5;                                    // quanto cada cortina cobre da janela (aberta: só presa no canto)
          const porta = (x: number, abre: number, lado: 1 | -1) => (
            <g>
              <path d={`M${x - 24},${PISO} L${x - 24},${PISO - 76} Q${x},${PISO - 100} ${x + 24},${PISO - 76} L${x + 24},${PISO} Z`} fill="#1d1420" stroke={T.texto} strokeWidth={3} />
              {/* folha da porta girando na dobradiça (lado de fora) */}
              <g transform={`translate(${x - 24 * lado} 0) scale(${1 - abre * 0.85} 1) translate(${-(x - 24 * lado)} 0)`}>
                <path d={`M${x - 22},${PISO} L${x - 22},${PISO - 75} Q${x},${PISO - 97} ${x + 22},${PISO - 75} L${x + 22},${PISO} Z`} fill="#8a4f24" stroke="#3e2410" strokeWidth={2.5} />
                {[-11, 0, 11].map((dx) => <line key={dx} x1={x + dx} y1={PISO - 84 + Math.abs(dx) * 0.6} x2={x + dx} y2={PISO - 4} stroke="#5a3214" strokeWidth={2} />)}
                <circle cx={x + 14 * lado} cy={PISO - 42} r={3.5} fill={ESPETO_OURO} />
              </g>
              {/* lampião roxo (combina com o fogo do Cérbero) */}
              <g transform={`translate(${x} ${PISO - 112})`}><rect x={-6} y={-10} width={12} height={16} rx={3} fill="#2a2030" /><ellipse cx={0} cy={-2} rx={3.5} ry={5 + Math.sin(frame / 4) * 1.2} fill="#c06bff" /></g>
            </g>
          );
          const entrando = props.cartoes.some((c) => c.fase === "maquina" && desde(c.tMov) > PASSE.porta - 10 && desde(c.tMov) < PASSE.porta + 18);
          const saindoAgora = props.cartoes.some((c) => c.fase === "saida" && desde(c.tFase) < 22);
          return (
            <g>
              {/* chaminé com fumaça enquanto trabalha */}
              <rect x={R - 92} y={TOPO - 84} width={30} height={60} fill="#8a3b2a" stroke={T.texto} strokeWidth={3} />
              <rect x={R - 96} y={TOPO - 90} width={38} height={10} fill="#5a2418" stroke={T.texto} strokeWidth={3} />
              {ativo ? [0, 1, 2].map((k) => { const z = (frame * 0.9 + k * 22) % 66; return <circle key={k} cx={R - 77 + Math.sin(z / 9) * 8 + z * 0.4} cy={TOPO - 96 - z * 1.3} r={8 + z / 5} fill="#cfc8d8" opacity={0.7 * (1 - z / 66)} />; }) : null}
              {/* paredes */}
              <rect x={L} y={TOPO} width={R - L} height={PISO - TOPO} fill={parede} stroke={T.texto} strokeWidth={4} />
              {Array.from({ length: 7 }, (_, k) => <line key={k} x1={L} y1={TOPO + 40 + k * 46} x2={R} y2={TOPO + 40 + k * 46} stroke={T.texto} strokeWidth={1.5} opacity={0.12} />)}
              {/* telhado com a placa */}
              <polygon points={`${L - 18},${TOPO + 6} ${R + 18},${TOPO + 6} ${R - 40},${TOPO - 58} ${L + 40},${TOPO - 58}`} fill="#6e3226" stroke={T.texto} strokeWidth={4} strokeLinejoin="round" />
              {Array.from({ length: 3 }, (_, k) => <line key={k} x1={L - 4 + k * 20} y1={TOPO - 12 - k * 16} x2={R + 4 - k * 20} y2={TOPO - 12 - k * 16} stroke="#4a1c14" strokeWidth={2.5} />)}
              <g transform={`translate(${(L + R) / 2} ${TOPO - 30})`}>
                <rect x={-86} y={-20} width={172} height={38} rx={8} fill={T.painelBg} stroke={T.texto} strokeWidth={3} />
                <Txt P={P} y={-1} s={22} cor={T.painelTexto}>OLLAMA</Txt>
              </g>
              {/* engrenagens e relógio */}
              {[[L + 24, 1], [L + 50, -1]].map(([gx, d], k) => (
                <g key={k} transform={`translate(${gx} ${TOPO + 22}) rotate(${engr * (d as number)})`}>
                  {Array.from({ length: 8 }, (_, j) => <rect key={j} x={-3} y={-13} width={6} height={8} fill={T.acento} transform={`rotate(${j * 45})`} />)}
                  <circle r={9} fill={T.acento} /><circle r={4} fill={parede} />
                </g>
              ))}
              <g transform={`translate(${R - 30} ${TOPO + 26})`}>
                <circle r={20} fill="#fffaf2" stroke={T.texto} strokeWidth={3} />
                {Array.from({ length: 12 }, (_, k) => <line key={k} x1={0} y1={-16} x2={0} y2={-13} stroke={T.texto} strokeWidth={1.5} transform={`rotate(${k * 30})`} />)}
                <line x1={0} y1={0} x2={0} y2={-14} stroke={T.acento} strokeWidth={2.5} strokeLinecap="round" transform={`rotate(${seg * 6})`} />
                <circle r={2.5} fill={T.texto} />
                <text y={36} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={10} fill={T.texto}>{`${Math.floor(seg)}s`}</text>
              </g>
              {/* placa do que está fazendo, pendurada */}
              {dentro ? <g transform={`translate(${(L + R) / 2} ${TOPO + 20}) rotate(${Math.sin(frame / 14) * 2})`}>
                <line x1={-40} y1={-16} x2={-40} y2={-4} stroke={T.texto} strokeWidth={2} /><line x1={40} y1={-16} x2={40} y2={-4} stroke={T.texto} strokeWidth={2} />
                <rect x={-66} y={-6} width={132} height={24} rx={6} fill={T.acento} stroke={T.texto} strokeWidth={2} />
                <text y={11} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={9} fill="#fff">{(ACOES[cena ?? "pensar"] ?? ACOES.pensar).g}</text>
              </g> : null}
              {/* janela grande: lá dentro ele aparece trabalhando */}
              <rect x={J.x - 10} y={J.y - 10} width={J.w + 20} height={J.h + 20} rx={8} fill="#6b3a1a" stroke={T.texto} strokeWidth={3} />
              <g transform={`translate(${J.x} ${J.y}) scale(${OFI.janela.esc})`}>
                <rect x={0} y={0} width={CENA_W} height={CENA_H} fill={aberta ? "#fff4d6" : "#d6d3e2"} />
                <clipPath id="palco"><rect x={0} y={0} width={CENA_W} height={CENA_H} /></clipPath>
                <g clipPath="url(#palco)"><g filter={PELE_JANELA}><g transform={`translate(${CENA_W / 2} ${CENA_H + 6}) scale(1.2) translate(${-CENA_W / 2} ${-CENA_H})`}>
                  {dentro ? React.createElement(ATUACOES[cena ?? "pensar"] ?? ATUACOES.pensar, { model: dentro.model, f: frame, a: T.acento, tinta: "#2a2a2e", estado: "trabalhando", vivo: vivoDele })
                    : !ativo && lembranca ? <Reacao model={lembranca.model} f={frame} a={T.acento} tinta="#2a2a2e" estado={lembranca.ok === false ? "susto" : "feliz"} />
                    : null}
                </g></g></g>
                {/* cortinas */}
                {[0, 1].map((k) => { const w = CENA_W * cort, x0 = k ? CENA_W - w : 0;
                  return <g key={k}><rect x={x0} y={0} width={w} height={CENA_H} fill="#a8263a" />
                    {[0.25, 0.5, 0.75].map((t) => <line key={t} x1={x0 + w * t} y1={0} x2={x0 + w * t} y2={CENA_H} stroke="#7a1626" strokeWidth={5} />)}</g>; })}
                <rect x={0} y={0} width={CENA_W} height={22} fill="#7a1626" />
                {!aberta ? <g transform={`translate(${CENA_W / 2} ${CENA_H / 2})`}><rect x={-96} y={-20} width={192} height={40} rx={6} fill="#fffaf2" stroke="#2a2a2e" strokeWidth={3} />
                  <text y={7} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={14} fill="#2a2a2e">VOLTO JÁ</text></g> : null}
              </g>
              {/* ordem de serviço pregada embaixo da janela: QUAL é a tarefa e para quem (fica enquanto ele trabalha) */}
              {(() => {
                const os = dentro ?? (!ativo ? lembranca : undefined);
                if (!os || !os.titulo) return null;
                const pal = os.titulo.split(" "); const ls: string[] = [""];
                for (const w of pal) { const k = ls.length - 1; if ((ls[k] + " " + w).trim().length > 27 && ls[k]) { if (ls.length === 2) { ls[1] += "…"; break; } ls.push(w); } else ls[k] = (ls[k] + " " + w).trim(); }
                return <g transform={`translate(${MAQ.x} 422) rotate(${-1.5 + Math.sin(frame / 40) * 0.6})`}>
                  <rect x={-128} y={0} width={256} height={68} rx={3} fill="#fffaf2" stroke={T.texto} strokeWidth={2} />
                  <circle cx={0} cy={4} r={4} fill="#c0392b" stroke={T.texto} strokeWidth={1.5} />
                  <text x={-118} y={17} fontFamily='"Press Start 2P", monospace' fontSize={7} fill="#8a8a96">TAREFA</text>
                  <text x={118} y={17} textAnchor="end" fontFamily='"JetBrains Mono", monospace' fontSize={10} fill="#8a8a96">{`para ${os.app}`}</text>
                  {ls.map((l, k) => <text key={k} x={-118} y={36 + k * 16} fontFamily='"JetBrains Mono", monospace' fontSize={13} fontWeight={700} fill="#1e2a4a">{l}</text>)}
                </g>;
              })()}
              {/* portas: entra pela esquerda, sai pela direita */}
              {porta(OFI.portaE, entrando ? 1 : 0, 1)}
              {porta(OFI.portaS, saindoAgora ? 1 : 0, -1)}
            </g>
          );
        })()}
        {/* cartões (fila, máquina, saída, caindo); na fila, o mais longe primeiro: encavalados, a cabeça de cada um aparece */}
        {props.cartoes.map((c, i) => [c, i] as const).filter(([c]) => c.fase !== "maquina").sort(([a], [b]) => (b.fase === "fila" ? b.slot : -1) - (a.fase === "fila" ? a.slot : -1)).map(([c, i]) => desenhaCartao(c, i))}
        {props.mais ? (
          <g transform={`translate(${XMIN - CW / 2 + 30} ${PISO - CH - 30})`}>
            <rect x={-26} y={-16} width={72} height={30} rx={8} fill={T.acento} stroke={T.texto} strokeWidth={2} />
            <text x={10} y={6} textAnchor="middle" fontFamily='"Press Start 2P", monospace' fontSize={12} fill="#fff">{`+${props.mais}`}</text>
          </g>
        ) : null}
        {/* modelos chegando de paraquedas (downloads pelo Gateway) */}
        {pqs.map((pq, k) => desenhaParaquedas(pq, k))}
        {/* cancela */}
        <g transform={`translate(${GATE} ${PISO})`}>
          <rect x={-8} y={-150} width={16} height={150} rx={4} fill={T.texto} opacity={0.85} />
          <rect x={-18} y={-8} width={36} height={10} rx={3} fill={T.texto} opacity={0.85} />
          <g transform={`translate(0 -140) rotate(${ang})`}>
            <rect x={0} y={-8} width={170} height={16} rx={8} fill="#fff" stroke={T.texto} strokeWidth={2.5} />
            {Array.from({ length: 5 }, (_, k) => <rect key={k} x={12 + k * 32} y={-8} width={16} height={16} fill={pare ? "#e4572e" : T.acento} />)}
          </g>
          <circle cy={-140} r={10} fill={pare ? "#e4572e" : T.acento} stroke={T.texto} strokeWidth={2} />
        </g>
        {/* guardião: Cérbero anime (na frente da cancela: ele é o guarda do portão); dorme enquanto alguém passa */}
        <g transform={`translate(${GATE + 104 + treme} ${PISO + pulo})`}>
          <g filter={PELE}><Cerbero pose={poseCerb} f={frame} tp={tn >= 0 && tn < PASSE.acorda ? tn : tp} placa={{ cor: placaCor, texto: props.placa, esc: placaEsc, bal: balanço }} /></g>
        </g>
        {/* quem está passando: bolinho de mel voando, cantiga de ninar e ele na ponta dos pés (na frente do Cérbero) */}
        {desenhaNinar()}
        {props.cartoes.map((c, i) => [c, i] as const).filter(([c]) => c.fase === "maquina").map(([c, i]) => desenhaCartao(c, i))}
        {/* P.frente (filtro de tela cheia) removido: pesa demais no WindowServer */}
      </svg>
      {/* narração (kit: FraseCursor) */}
      {/* narração no chão, à direita: no céu ela cobria os paraquedas (pedido do Felipe, 03/12/2026) */}
      <div style={{ position: "absolute", right: 24, bottom: 10, maxWidth: 600, textAlign: "right" }}>
        <div style={{ display: "inline-block", background: T.painelBg, color: T.painelTexto, border: T.borda ?? `3px solid ${T.texto}`, borderRadius: T.raio ?? 10, boxShadow: T.sombra, padding: "8px 16px", textAlign: "left" }}>
          <FraseCursor key={props.tFrase} texto={props.frase} inicio={Math.max(0, frame - desde(props.tFrase))} passo={5} cor={T.painelTexto} acento={T.acento} tamanho={19} style={{ fontFamily: T.font, fontWeight: T.peso ?? 800, letterSpacing: "-0.01em" }} />
        </div>
      </div>
      {/* carimbos na saída (kit: Carimbo) */}
      {saindo.map((c) => (
        <div key={`s${c.id}`} style={{ position: "absolute", right: 24, top: PISO - CH - 86, textAlign: "right", whiteSpace: "nowrap" }}>
          <Carimbo texto={c.ok === false ? "FALHOU" : "FEITO ✓"} inicio={Math.max(0, frame - desde(c.tFase)) + 10} cor={c.ok === false ? "#e4572e" : "#2f8f4e"} tamanho={26} style={{ background: "rgba(255,255,255,.9)", fontWeight: 900, whiteSpace: "nowrap" }} />
        </div>
      ))}
      {/* feed */}
      <div style={{ position: "absolute", left: 30, maxWidth: 560, bottom: 10, fontFamily: '"JetBrains Mono", monospace', fontSize: 14, color: T.painelTexto, background: T.painelBg, opacity: 0.92, lineHeight: 1.45, padding: "6px 12px", borderRadius: 8, border: `2px solid ${T.texto}` }}>
        {props.feed.slice(0, 3).map((l, k) => <div key={k} style={{ opacity: k ? 0.6 : 1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{l}</div>)}
      </div>
    </AbsoluteFill>
  );
};
