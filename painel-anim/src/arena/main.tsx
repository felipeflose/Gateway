// A Crônica do Coliseu de Prometeu (Felipe, 30/12/2026): cada cena é um fato dos registros. A prova vira combate (um
// golpe por item), o modelo apagado desce ao Hades, o baixado nasce do raio de Zeus, o banido vai ao Tártaro.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { MundoVivo } from "./Mundo";
import { AbsoluteFill, Img, interpolate, random, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";

type Golpe = { pede: string; ok: boolean };
type Evento = { tipo: "luta" | "hades" | "nasce" | "tartaro" | "agora"; t: number; modelo: string; funcao?: string; golpes?: Golpe[]; motivo?: string };
export type Heroi = { modelo: string; lugar: string; na_fila: number; instalado: boolean; notas: { funcao: string; acertos: number; total: number }[] };
export type Mundo = { herois: Heroi[]; luta: { modelo: string; funcao: string; golpes: number; total: number } | null };
type Dados = { eventos: Evento[]; mundo?: Mundo; modo?: "mundo" | "cronica" };

export const FPS = 30, W = 1200, H = 620;
export const arte = (c: string) => ((window as any).ARENA_ARTE || "/static/olimpo/") + c;
const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const OURO = "#e8b84b", PERGAMINHO = "#f4e7c5", SANGUE = "#d9534f", LOURO = "#7fb069", TINTA = "#1b1408";
export const SERIFA = "'Cinzel', 'Trajan Pro', Palatino, 'Palatino Linotype', Georgia, serif";

export const MONSTROS: Record<string, { nome: string; prova: string; cor: string }> = {
  codigo_patch: { nome: "Hidra de Lerna", prova: "Código", cor: "#4f8a5b" },
  triagem_json: { nome: "Esfinge de Tebas", prova: "Triagem", cor: "#c99a3f" },
  sdd_spec: { nome: "Minotauro", prova: "Spec", cor: "#8b5a3c" },
  sql_dados: { nome: "Cérbero", prova: "SQL", cor: "#5b5470" },
  devsecops: { nome: "Medusa", prova: "Segurança", cor: "#5e9c8f" },
  juiz_kpi: { nome: "Quimera", prova: "Juiz de KPI", cor: "#b35c3a" },
};
export const curto = (m: string) => m.replace(/:latest$/, "");
export const hora = (t: number) => new Date(t * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
export const matiz = (m: string) => Math.floor(random(m.split(":")[0]) * 360);
const duracao = (e: Evento) => (e.tipo === "luta" ? 96 + Math.min(21, e.golpes?.length || 0) * 9 : e.tipo === "agora" ? 150 : 110);
export const L = { stroke: TINTA, strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;

// ---------- personagens ----------
export const Hoplita: React.FC<{ m: string; lanca?: number; sombra?: boolean }> = ({ m, lanca = 0, sombra }) => {
  const h = matiz(m), capa = sombra ? "#9fb4c7" : `hsl(${h},62%,45%)`, bronze = sombra ? "#b9c7d6" : "#c99a3f";
  return (
    <g opacity={sombra ? 0.6 : 1}>
      <path d="M-14,-62 Q-52,-20 -40,38 L-8,26 Z" fill={capa} {...L} />
      <path d="M-14,24 L-22,62 M10,24 L20,62" {...L} strokeWidth={11} stroke="#a9744f" />
      <path d="M-22,62 h-10 M20,62 h12" {...L} strokeWidth={8} stroke={bronze} />
      <path d="M-20,-50 L18,-50 L22,8 L-24,8 Z" fill={bronze} {...L} />
      <path d="M-24,8 l-4,22 l13,-6 l5,9 l9,-9 l10,9 l5,-9 l12,6 l-4,-22 Z" fill={capa} {...L} />
      <g transform={`translate(${lanca},0)`}>
        <path d="M-30,-22 L118,-44" {...L} strokeWidth={7} stroke="#8a5a33" />
        <path d="M118,-44 l26,-9 l-14,16 l-17,4 Z" fill="#e8ecf2" {...L} strokeWidth={2.5} />
      </g>
      <circle cx={0} cy={-76} r={24} fill="#d9a577" {...L} />
      <path d="M-27,-72 Q-30,-108 2,-108 Q32,-106 28,-78 L12,-80 L10,-62 L2,-80 L-14,-80 L-14,-60 L-27,-64 Z" fill={bronze} {...L} />
      <path d="M-28,-98 Q-8,-142 34,-106 Q14,-112 2,-108 Q-14,-110 -28,-98 Z" fill={capa} {...L} />
      <circle cx={26} cy={-14} r={34} fill={bronze} {...L} />
      <circle cx={26} cy={-14} r={25} fill={capa} {...L} strokeWidth={2} />
      <text x={26} y={-3} textAnchor="middle" fontSize={30} fontWeight={800} fill={PERGAMINHO} fontFamily={SERIFA}>{curto(m)[0].toUpperCase()}</text>
    </g>
  );
};

const Cobra: React.FC<{ x: number; y: number; cx: number; cy: number; cor: string; corta?: number; g?: number }> = ({ x, y, cx, cy, cor, corta = 0, g = 26 }) => (
  <g opacity={1 - corta} transform={`translate(0,${corta * 60})`}>
    <path d={`M0,40 Q${cx},${cy} ${x},${y}`} fill="none" stroke={TINTA} strokeWidth={g + 6} strokeLinecap="round" />
    <path d={`M0,40 Q${cx},${cy} ${x},${y}`} fill="none" stroke={cor} strokeWidth={g} strokeLinecap="round" />
    <ellipse cx={x - 8} cy={y} rx={g * 0.85} ry={g * 0.62} fill={cor} {...L} />
    <circle cx={x - 14} cy={y - 5} r={3.5} fill="#ffd23f" />
    <path d={`M${x - g},${y + 3} l-12,3 l9,3`} fill="none" stroke={SANGUE} strokeWidth={2.5} />
  </g>
);

export const Monstro: React.FC<{ f: string; mortas: number }> = ({ f, mortas }) => {   // mortas: 0..1, o quanto já apanhou
  const q = useCurrentFrame(), c = MONSTROS[f]?.cor || "#777", b = Math.sin(q / 9) * 6;
  if (f === "codigo_patch") return (
    <g>
      {[[-130, -40, -30, -20], [-105, -108, -10, -100], [-30, -150, 30, -90], [40, -128, 50, -60], [-140, 20, -60, 40]].map(([x, y, cx, cy], i) => (
        <Cobra key={i} x={x + Math.sin(q / 11 + i) * 8} y={y + Math.cos(q / 9 + i) * 8} cx={cx} cy={cy} cor={c} corta={mortas * 5 > i + 0.6 ? 1 : 0} />
      ))}
      <ellipse cx={20} cy={55} rx={95} ry={55} fill={c} {...L} />
      <path d="M95,70 Q175,40 165,-15" fill="none" stroke={c} strokeWidth={22} strokeLinecap="round" />
    </g>
  );
  if (f === "devsecops") return (
    <g transform={`translate(0,${b})`}>
      {Array.from({ length: 9 }, (_, i) => { const a = Math.PI * (1.05 + i * 0.11); return (
        <Cobra key={i} g={13} x={Math.cos(a) * 112 + Math.sin(q / 6 + i) * 9} y={Math.sin(a) * 112 - 20} cx={Math.cos(a) * 40} cy={Math.sin(a) * 130 - 30} cor={c} corta={mortas * 9 > i + 0.6 ? 1 : 0} />); })}
      <ellipse cy={-5} rx={58} ry={70} fill="#a8c49a" {...L} />
      <path d="M-34,-20 q14,-12 26,0 M10,-20 q14,-12 26,0" fill="none" {...L} />
      <circle cx={-21} cy={-12} r={7} fill="#ffd23f" /><circle cx={23} cy={-12} r={7} fill="#ffd23f" />
      <path d="M-22,30 q22,-14 44,0 q-22,14 -44,0 Z" fill={SANGUE} {...L} />
    </g>
  );
  const Cabeca: React.FC<{ x: number; y: number; s: number; chifre?: boolean; juba?: boolean; viva: boolean }> = ({ x, y, s, chifre, juba, viva }) => (
    <g transform={`translate(${x},${y + b}) scale(${s})`} opacity={viva ? 1 : 0.18}>
      {juba && <circle r={66} fill="#8a4b23" {...L} strokeDasharray="14 9" strokeWidth={14} />}
      {chifre && <path d="M-36,-30 Q-92,-44 -78,-96 Q-58,-56 -22,-48 M36,-30 Q92,-44 78,-96 Q58,-56 22,-48" fill={PERGAMINHO} {...L} />}
      <path d="M-48,-30 Q0,-72 48,-30 L36,34 Q0,70 -36,34 Z" fill={c} {...L} />
      <circle cx={-18} cy={-12} r={8} fill="#ffd23f" /><circle cx={18} cy={-12} r={8} fill="#ffd23f" />
      <path d="M-22,26 l8,14 l8,-10 l6,12 l6,-12 l8,10 l8,-14" fill={PERGAMINHO} {...L} strokeWidth={2} />
    </g>
  );
  const corpo = <><ellipse cx={30} cy={50} rx={105} ry={58} fill={c} {...L} /><path d="M-40,85 v42 M10,95 v32 M70,95 v32 M115,75 v52" {...L} strokeWidth={17} stroke={c} /></>;
  if (f === "sql_dados") return <g>{corpo}<Cabeca x={-95} y={5} s={0.85} viva={mortas < 0.34} /><Cabeca x={55} y={-75} s={0.85} viva={mortas < 0.99} /><Cabeca x={-35} y={-55} s={1} viva={mortas < 0.67} /></g>;
  if (f === "sdd_spec") return <g>{corpo}<Cabeca x={-45} y={-45} s={1.35} chifre viva /></g>;
  if (f === "triagem_json") return (
    <g>{corpo}<path d={`M30,10 Q120,-${120 + b} 165,-60 Q110,-40 90,20 Z`} fill={PERGAMINHO} {...L} />
      <Cabeca x={-55} y={-50} s={1.1} viva /><path d="M-118,-95 Q-55,-150 8,-95 L18,-30 L-2,-80 L-108,-80 L-128,-30 Z" fill="#2f5d8a" {...L} /></g>);
  return <g>{corpo}<path d={`M125,40 Q200,${-20 + b} 150,-70`} fill="none" stroke="#4f8a5b" strokeWidth={18} strokeLinecap="round" /><Cabeca x={40} y={-70} s={0.7} chifre viva={mortas < 0.5} /><Cabeca x={-60} y={-40} s={1.15} juba viva /></g>;
};

// ---------- cenário ----------
export const Fundo: React.FC<{ img: string; escuro?: number }> = ({ img, escuro = 0.6 }) => {
  const q = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: TINTA }}>
      <Img src={arte(img)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${1.04 + q / 4000})` }} />
      <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 70%, rgba(20,12,4,${escuro - 0.25}) 0%, rgba(12,8,4,${escuro + 0.25}) 80%)` }} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        {Array.from({ length: 40 }, (_, i) => (
          <circle key={i} cx={random("x" + i) * W + Math.sin(q / 20 + i) * 12} cy={H - ((random("y" + i) * H + q * (0.6 + random("v" + i))) % H)} r={1 + random("r" + i) * 2.2} fill="#ffb347" opacity={0.25 + random("o" + i) * 0.5} />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

const Faixa: React.FC<{ topo: string; titulo: string; cor?: string }> = ({ topo, titulo, cor = OURO }) => {
  const q = useCurrentFrame(), { fps } = useVideoConfig(), s = spring({ frame: q, fps, config: { damping: 13 } });
  return (
    <div style={{ position: "absolute", top: 18, left: 0, right: 0, textAlign: "center", fontFamily: SERIFA, opacity: s, transform: `translateY(${(1 - s) * -40}px)` }}>
      <div style={{ color: PERGAMINHO, fontSize: 17, letterSpacing: 4, opacity: 0.85 }}>{topo}</div>
      <div style={{ color: cor, fontSize: 36, fontWeight: 800, textShadow: "0 3px 10px #000" }}>{titulo}</div>
    </div>
  );
};

export const Retrato: React.FC<{ quem: string; x: number; y: number; legenda: string; r?: number }> = ({ quem, x, y, legenda, r = 58 }) => (
  <div style={{ position: "absolute", left: x - r, top: y - r, width: r * 2, textAlign: "center", fontFamily: SERIFA }}>
    <Img src={arte(`rosto/${quem}.jpg`)} style={{ width: r * 2, height: r * 2, borderRadius: "50%", objectFit: "cover", border: `4px solid ${OURO}`, boxShadow: "0 6px 20px #000", boxSizing: "border-box" }} />
    <div style={{ color: PERGAMINHO, fontSize: 14, marginTop: 4, textShadow: "0 2px 6px #000" }}>{legenda}</div>
  </div>
);

const Nome: React.FC<{ x: number; y: number; m: string }> = ({ x, y, m }) => (
  <text x={x} y={y} textAnchor="middle" fontSize={22} fontWeight={800} fontFamily={SERIFA} fill={PERGAMINHO} stroke={TINTA} strokeWidth={5} paintOrder="stroke">{curto(m)}</text>
);

// ---------- cenas ----------
const Luta: React.FC<{ e: Evento; agora?: boolean }> = ({ e, agora }) => {
  const q = useCurrentFrame(), { fps } = useVideoConfig();
  const golpes = e.golpes || [], PASSO = 9, INI = 40;
  const i = agora ? Math.floor(q / 20) : Math.floor((q - INI) / PASSO);
  const dado = golpes.slice(0, Math.max(0, i + 1)), atual = golpes[i], fase = agora ? (q % 20) : (q - INI) % PASSO;
  const certos = golpes.filter((g) => g.ok).length, pct = golpes.length ? certos / golpes.length : 0;
  const bateu = atual ? atual.ok : agora && i % 2 === 0;
  const golpeando = agora || Boolean(atual);
  const lanca = golpeando && bateu ? interpolate(fase, [0, 3, 8], [0, 190, 0], preso) : 0;
  const recua = golpeando && !bateu ? interpolate(fase, [0, 3, 8], [0, -36, 0], preso) : 0;
  const treme = golpeando && bateu && fase > 2 && fase < 7 ? (fase % 2 ? 9 : -9) : 0;
  const avanca = golpeando && !bateu ? interpolate(fase, [0, 3, 8], [0, -120, 0], preso) : 0;
  const entra = spring({ frame: q - 6, fps, config: { damping: 15 } });
  const fim = !agora && q > INI + golpes.length * PASSO + 4;
  const sv = spring({ frame: q - (INI + golpes.length * PASSO + 4), fps, config: { damping: 9 } });
  const m = MONSTROS[e.funcao || ""] || MONSTROS.codigo_patch;
  const veredito = pct >= 0.75 ? ["COROADO DE LOUROS", LOURO] : pct >= 0.4 ? ["SOBREVIVEU À ARENA", OURO] : ["CAIU NA ARENA", SANGUE];
  const caiu = fim && pct < 0.4;
  return (
    <AbsoluteFill>
      <Fundo img="fundo/templo.jpg" />
      <Faixa topo={agora ? "AGORA NA ARENA" : `${hora(e.t)} · PROVA DE ${m.prova.toUpperCase()}`} titulo={`${curto(e.modelo)}  ×  ${m.nome}`} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <ellipse cx={600} cy={500} rx={500} ry={70} fill="#b08d57" opacity={0.55} stroke={OURO} strokeWidth={3} />
        <ellipse cx={330 - (1 - entra) * 420} cy={495} rx={80} ry={14} fill="#000" opacity={0.35} />
        <g transform={`translate(${330 - (1 - entra) * 420 + lanca * 0.45 + recua},${420 + (caiu ? 40 : Math.sin(q / 8) * 3)}) rotate(${caiu ? -80 * Math.min(1, sv) : 0}) scale(1.35)`}>
          <Hoplita m={e.modelo} lanca={lanca * 0.45} />
        </g>
        <ellipse cx={880} cy={498} rx={150} ry={18} fill="#000" opacity={0.35} />
        <g transform={`translate(${880 + treme + avanca + (1 - entra) * 420},${380}) scale(1.05)`}><Monstro f={e.funcao || "codigo_patch"} mortas={golpes.length ? dado.filter((g) => g.ok).length / golpes.length : 0} /></g>
        {golpeando && fase >= 2 && fase <= 6 && (bateu
          ? <g transform="translate(760,370)" stroke="#fff6d5" strokeWidth={6} strokeLinecap="round">{[0, 45, 90, 135, 180, 225, 270, 315].map((a) => <line key={a} x1={18} x2={52} transform={`rotate(${a})`} />)}</g>
          : <path d="M300,330 q60,40 20,120 M340,320 q60,50 10,130" fill="none" stroke={SANGUE} strokeWidth={8} strokeLinecap="round" />)}
        <Nome x={330} y={535} m={e.modelo} />
        {/* um selo por golpe */}
        {golpes.map((g, k) => { const x = 600 - (golpes.length * 24) / 2 + k * 24 + 12, visto = k < dado.length; return (
          <g key={k} transform={`translate(${x},590) scale(${visto ? 1 : 0.75})`}>
            <circle r={10} fill={visto ? (g.ok ? LOURO : SANGUE) : "#3a2f1e"} stroke={OURO} strokeWidth={1.5} />
            {visto && <path d={g.ok ? "M-4,0 l3,4 l6,-8" : "M-3,-3 l6,6 M3,-3 l-6,6"} fill="none" stroke="#fff" strokeWidth={2.4} strokeLinecap="round" />}
          </g>); })}
      </svg>
      {atual && !fim && (
        <div style={{ position: "absolute", top: 118, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <div style={{ background: PERGAMINHO, color: TINTA, fontFamily: SERIFA, fontSize: 20, padding: "8px 26px", borderRadius: 6, border: `3px double ${OURO}`, boxShadow: "0 6px 18px #000a" }}>
            {atual.pede} <b style={{ color: atual.ok ? "#2f6b2a" : "#a32b27" }}>{atual.ok ? "— acertou" : "— errou"}</b>
          </div>
        </div>
      )}
      {agora && <div style={{ position: "absolute", bottom: 34, left: 0, right: 0, textAlign: "center", color: PERGAMINHO, fontFamily: SERIFA, fontSize: 18 }}>o combate está acontecendo na fila de IA</div>}
      {fim && (
        <div style={{ position: "absolute", top: 160, left: 0, right: 0, textAlign: "center", fontFamily: SERIFA, transform: `scale(${sv})` }}>
          <div style={{ display: "inline-block", background: "rgba(20,12,4,.88)", border: `4px double ${veredito[1]}`, borderRadius: 10, padding: "14px 44px" }}>
            <div style={{ color: veredito[1], fontSize: 38, fontWeight: 800 }}>{pct >= 0.75 ? "🌿 " : ""}{veredito[0]}{pct >= 0.75 ? " 🌿" : ""}</div>
            <div style={{ color: PERGAMINHO, fontSize: 24 }}>{certos} de {golpes.length} golpes certeiros</div>
          </div>
        </div>
      )}
      <Retrato quem="prometeu" x={82} y={86} legenda="Prometeu julga" r={52} />
    </AbsoluteFill>
  );
};

const Hades: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), x = interpolate(q, [0, 110], [130, 940], preso), onda = (a: number) => Math.sin(q / 9 + a) * 7;
  return (
    <AbsoluteFill>
      <Fundo img="fundo/marmore-creme.jpg" escuro={0.8} />
      <Faixa topo={`${hora(e.t)} · SAIU DO DISCO`} titulo={`${curto(e.modelo)} desce ao Hades`} cor="#b9c7d6" />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <g transform={`translate(${x},${430 + onda(0)})`}>
          <g transform="translate(20,-52) scale(1.05)"><Hoplita m={e.modelo} sombra /></g>
          <path d="M-190,0 Q-150,75 0,78 Q160,75 205,-20 Q130,28 0,26 Q-130,28 -190,0 Z" fill="#4a3424" {...L} />
          <path d="M-110,-95 L-155,62" {...L} strokeWidth={7} stroke="#8a5a33" />
          <path d="M-138,-80 Q-118,-130 -92,-80 L-80,14 L-146,14 Z" fill="#1d1a22" {...L} />
          <circle cx={-121} cy={-84} r={4} fill="#ffd23f" /><circle cx={-108} cy={-84} r={4} fill="#ffd23f" />
          <Nome x={20} y={118} m={e.modelo} />
        </g>
        {[0, 1, 2, 3].map((k) => (
          <path key={k} d={`M0,${505 + k * 30 + onda(k)} ` + Array.from({ length: 13 }, (_, i) => `q50,${i % 2 ? 16 : -16} 100,0`).join(" ")} fill="none" stroke="#5f8f9a" strokeWidth={6} opacity={0.75 - k * 0.14} />
        ))}
      </svg>
      <Retrato quem="hades" x={1090} y={200} legenda="Hades aguarda" />
      <Retrato quem="caronte" x={90} y={200} legenda="Caronte rema" />
    </AbsoluteFill>
  );
};

const Nasce: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), { fps } = useVideoConfig(), s = spring({ frame: q - 26, fps, config: { damping: 8 } });
  const clarao = interpolate(q, [18, 22, 40], [0, 0.85, 0], preso);
  return (
    <AbsoluteFill>
      <Fundo img="fundo/templo.jpg" escuro={0.65} />
      <Faixa topo={`${hora(e.t)} · CHEGOU AO DISCO`} titulo={`${curto(e.modelo)} nasce do raio de Zeus`} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        {q > 16 && q < 44 && <path d="M930,0 L820,190 L880,196 L690,330 L745,338 L615,470" fill="none" stroke="#fff6b0" strokeWidth={13} strokeLinejoin="round" />}
        <circle cx={600} cy={430} r={interpolate(q, [24, 70], [20, 260], preso)} fill="none" stroke={OURO} strokeWidth={6} opacity={interpolate(q, [24, 70], [0.9, 0], preso)} />
        <g transform={`translate(600,430) scale(${s * 1.7})`}><Hoplita m={e.modelo} /></g>
        <Nome x={600} y={580} m={e.modelo} />
      </svg>
      <AbsoluteFill style={{ background: "#fff", opacity: clarao }} />
      <Retrato quem="zeus" x={1090} y={170} legenda="Zeus" />
    </AbsoluteFill>
  );
};

const Tartaro: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), y = interpolate(q, [0, 45], [180, 420], preso);
  return (
    <AbsoluteFill>
      <Fundo img="fundo/tartaro-lava.jpg" escuro={0.45} />
      <Faixa topo={`${hora(e.t)} · BANIDO`} titulo={`${curto(e.modelo)} acorrentado no Tártaro`} cor={SANGUE} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <g transform={`translate(600,${y}) scale(1.6)`}><Hoplita m={e.modelo} /></g>
        {[[0, 0], [W, 0], [0, H], [W, H]].map(([x0, y0], k) => <line key={k} x1={x0} y1={y0} x2={600} y2={y - 30} stroke="#8d8d96" strokeWidth={13} strokeDasharray="20 9" strokeLinecap="round" opacity={interpolate(q, [40, 55], [0, 1], preso)} />)}
        <Nome x={600} y={575} m={e.modelo} />
      </svg>
      {e.motivo && <div style={{ position: "absolute", bottom: 12, left: 60, right: 60, textAlign: "center", color: PERGAMINHO, fontFamily: SERIFA, fontSize: 16 }}>{e.motivo}</div>}
    </AbsoluteFill>
  );
};

const Cena: React.FC<{ e: Evento }> = ({ e }) => (e.tipo === "hades" ? <Hades e={e} /> : e.tipo === "nasce" ? <Nasce e={e} /> : e.tipo === "tartaro" ? <Tartaro e={e} /> : <Luta e={e} agora={e.tipo === "agora"} />);

const inicios = (ev: Evento[]) => ev.reduce<number[]>((a, e, i) => (i ? [...a, a[i - 1] + duracao(ev[i - 1])] : [0]), []);

const Cronica: React.FC<{ d: Dados }> = ({ d }) => {
  const de = inicios(d.eventos);
  if (!d.eventos.length) return <AbsoluteFill><Fundo img="fundo/templo.jpg" /><Faixa topo="O COLISEU ESTÁ EM SILÊNCIO" titulo="nenhum combate nos registros" /></AbsoluteFill>;
  return <AbsoluteFill>{d.eventos.map((e, i) => <Sequence key={e.tipo + e.modelo + e.t} from={de[i]} durationInFrames={duracao(e)}><Cena e={e} /></Sequence>)}</AbsoluteFill>;
};

// ---------- montagem ----------
let casa: HTMLDivElement | null = null, player: PlayerRef | null = null, mostrar: ((d: Dados) => void) | null = null;

const Tela: React.FC<{ inicial: Dados }> = ({ inicial }) => {
  const [d, setD] = React.useState(inicial);
  mostrar = setD;
  const total = Math.max(120, d.eventos.reduce((s, e) => s + duracao(e), 0));
  const comum = { fps: FPS, compositionWidth: W, compositionHeight: H, style: { width: "100%" }, autoPlay: true, loop: true, acknowledgeRemotionLicense: true,
    ref: (p: PlayerRef | null) => { player = p; } };
  return d.modo === "cronica" || !d.mundo
    ? <Player key="c" {...comum} component={Cronica} inputProps={{ d }} durationInFrames={total} controls showVolumeControls={false} />
    : <Player key="m" {...comum} component={MundoVivo} inputProps={{ mundo: d.mundo }} durationInFrames={FPS * 3600 * 12} clickToPlay={false} />;
};

// O painel redesenha a aba a cada poucos segundos: a mesma caixa volta para o lugar, e a animação não recomeça.
export const por = (el: HTMLElement, d: Dados) => {
  if (!casa) {
    casa = document.createElement("div");
    el.appendChild(casa);
    createRoot(casa).render(<Tela inicial={d} />);
    return;
  }
  if (casa.parentElement !== el) { el.appendChild(casa); player?.play(); }
  mostrar?.(d);
};
// para conferir um quadro parado (captura de tela)
export const parar = (quadro: number) => { player?.pause(); player?.seekTo(quadro); };
