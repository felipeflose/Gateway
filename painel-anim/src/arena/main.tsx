// A Crônica do Coliseu de Prometeu (Felipe, 30/12/2026): cada cena é um fato dos registros. A prova vira combate (um
// golpe por item), o modelo apagado desce ao Hades, o baixado nasce do raio de Zeus, o banido vai ao Tártaro.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { MundoVivo } from "./Mundo";
import { Arma } from "./Armas";
import { Aguia, corDe, DE_PE, Gladiador, Golem, Prometeu } from "../mito/prometeu/Lutadores";
import { armaDe } from "../mito/prometeu/dados";
import { AbsoluteFill, Img, interpolate, random, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";

type Golpe = { pede: string; ok: boolean };
type Nomeada = { nome: string; icone: string };
type Evento = { tipo: "luta" | "hades" | "nasce" | "tartaro" | "agora"; t: number; modelo: string; arma?: Nomeada; funcao?: string; golpes?: Golpe[]; motivo?: string };
export type Heroi = { modelo: string; arma: Nomeada; empunha: string; lugar: string; na_fila: number; instalado: boolean; notas: { funcao: string; acertos: number; total: number }[] };
export type Mundo = { herois: Heroi[]; luta: { modelo: string; funcao: string; golpes: number; total: number } | null };
type Dados = { eventos: Evento[]; mundo?: Mundo; modo?: "mundo" | "cronica" };

export const FPS = 30, W = 1200, H = 620;
export const arte = (c: string) => ((window as any).ARENA_ARTE || "/static/olimpo/") + c;
const preso = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const OURO = "#e8b84b", PERGAMINHO = "#f4e7c5", SANGUE = "#d9534f", LOURO = "#7fb069", TINTA = "#1b1408";
export const SERIFA = "'Cinzel', 'Trajan Pro', Palatino, 'Palatino Linotype', Georgia, serif";

export const MONSTROS: Record<string, { nome: string; prova: string; cor: string }> = {
  codigo_patch: { nome: "Golem do Código", prova: "Código", cor: "#4f8a5b" },
  triagem_json: { nome: "Golem da Triagem", prova: "Triagem", cor: "#c99a3f" },
  sdd_spec: { nome: "Golem da Spec", prova: "Spec", cor: "#8b5a3c" },
  sql_dados: { nome: "Golem do SQL", prova: "SQL", cor: "#5b5470" },
  devsecops: { nome: "Golem da Segurança", prova: "Segurança", cor: "#5e9c8f" },
  juiz_kpi: { nome: "Golem do Juiz", prova: "Juiz de KPI", cor: "#b35c3a" },
};
export const curto = (m: string) => m.replace(/:latest$/, "");
export const hora = (t: number) => new Date(t * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
const duracao = (e: Evento) => (e.tipo === "luta" ? 96 + Math.min(21, e.golpes?.length || 0) * 9 : e.tipo === "agora" ? 150 : 110);
export const L = { stroke: TINTA, strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;

// ---------- os golens (um por prova, com a runa dela) ----------
const RUNA: Record<string, string> = { triagem_json: "{ }", codigo_patch: "</>", sdd_spec: "SPEC", sql_dados: "SQL", devsecops: "SEC", juiz_kpi: "KPI" };
export const Monstro: React.FC<{ f: string; mortas: number; golpe?: number; partiu?: number }> = ({ f, mortas, golpe = -1, partiu = -1 }) => {
  const q = useCurrentFrame();
  return <Golem f={q} runa={RUNA[f] ?? "?"} lado={-1} e={{ dano: mortas, partiu, golpe, soco: 0, vence: 0 }} />;
};

/** O Prometeu na tribuna, com a águia, como no coliseu da página dele. */
export const Tribuna: React.FC<{ x: number; y: number; s?: number; feliz?: boolean }> = ({ x, y, s = 1, feliz }) => {
  const q = useCurrentFrame();
  return (
    <g transform={`translate(${x},${y}) scale(${s})`}>
      <clipPath id="arena-trib"><rect x={-160} y={-330} width={320} height={246} /></clipPath>
      <g clipPath="url(#arena-trib)"><Prometeu f={q} a={{ mao: { x: 96, y: -196 + Math.sin(q / 14) * 4 }, maoE: { x: -70, y: -92 }, testa: feliz ? 0.6 : 0, boca: feliz ? 0.5 : 0, inclina: 0, olhar: 1, chama: 1, feliz }} /></g>
      <rect x={-130} y={-88} width={262} height={16} rx={3} fill="#fff3da" stroke={TINTA} strokeWidth={4} />
      <g transform="translate(-104,-88) scale(.8)"><Aguia f={q} susto={0} bica={0} /></g>
    </g>
  );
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

const Nome: React.FC<{ x: number; y: number; m: string }> = ({ x, y, m }) => (
  <text x={x} y={y} textAnchor="middle" fontSize={22} fontWeight={800} fontFamily={SERIFA} fill={PERGAMINHO} stroke={TINTA} strokeWidth={5} paintOrder="stroke">{curto(m)}</text>
);

const nomeDe = (e: Evento) => e.arma?.nome || curto(e.modelo);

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
  const veredito = pct >= 0.75 ? ["ARMA CONSAGRADA", LOURO] : pct >= 0.4 ? ["ARMA APROVADA COM RESSALVAS", OURO] : ["ARMA ROMBUDA", SANGUE];
  const caiu = fim && pct < 0.4;
  return (
    <AbsoluteFill>
      <Fundo img="fundo/templo.jpg" />
      <Faixa topo={agora ? "AGORA NA FORJA" : `${hora(e.t)} · PROVA DE ${m.prova.toUpperCase()}`} titulo={`${nomeDe(e)}  ×  ${m.nome}`} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <ellipse cx={600} cy={500} rx={500} ry={70} fill="#b08d57" opacity={0.55} stroke={OURO} strokeWidth={3} />
        <ellipse cx={330 - (1 - entra) * 420} cy={495} rx={80} ry={14} fill="#000" opacity={0.35} />
        <g transform={`translate(${330 - (1 - entra) * 420 + lanca * 0.45 + recua},495) scale(1.6)`}>
          <Gladiador f={q} arma={armaDe(nomeDe(e))} cor={corDe(e.modelo)} l={{ ...DE_PE, ang: golpeando ? interpolate(fase, [0, 3, 5, 9], [-105, 70, 70, 18], preso) : 18,
            passo: entra < 0.95 ? q / 3.2 : 0, queda: caiu ? Math.min(1, sv) : 0, festa: fim && pct >= 0.75 ? 1 : 0 }} />
        </g>
        <ellipse cx={880} cy={498} rx={150} ry={18} fill="#000" opacity={0.35} />
        <g transform={`translate(${880 + treme + avanca + (1 - entra) * 420},500) scale(1.35)`}>
          <Monstro f={e.funcao || "codigo_patch"} mortas={golpes.length ? dado.filter((g) => g.ok).length / golpes.length : 0}
            golpe={golpeando && bateu ? fase - 2 : -1} partiu={fim && pct >= 0.75 ? q - (INI + golpes.length * PASSO + 4) : -1} />
        </g>
        <Tribuna x={130} y={380} s={0.82} feliz={fim && pct >= 0.75} />
        {golpeando && fase >= 2 && fase <= 6 && (bateu
          ? <g transform="translate(760,370)" stroke="#fff6d5" strokeWidth={6} strokeLinecap="round">{[0, 45, 90, 135, 180, 225, 270, 315].map((a) => <line key={a} x1={18} x2={52} transform={`rotate(${a})`} />)}</g>
          : <path d="M300,330 q60,40 20,120 M340,320 q60,50 10,130" fill="none" stroke={SANGUE} strokeWidth={8} strokeLinecap="round" />)}
        <Nome x={330} y={540} m={e.modelo} />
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
    </AbsoluteFill>
  );
};

const Hades: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), x = interpolate(q, [0, 110], [130, 940], preso), onda = (a: number) => Math.sin(q / 9 + a) * 7;
  return (
    <AbsoluteFill>
      <Fundo img="fundo/marmore-creme.jpg" escuro={0.8} />
      <Faixa topo={`${hora(e.t)} · SAIU DO DISCO`} titulo={`${nomeDe(e)} desce ao Hades`} cor="#b9c7d6" />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <g transform={`translate(${x},${430 + onda(0)})`}>
          <g transform="translate(20,-18) rotate(-12) scale(1.35)"><Arma nome={nomeDe(e)} cinza /></g>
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
    </AbsoluteFill>
  );
};

const Nasce: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), { fps } = useVideoConfig(), s = spring({ frame: q - 26, fps, config: { damping: 8 } });
  const clarao = interpolate(q, [18, 22, 40], [0, 0.85, 0], preso);
  return (
    <AbsoluteFill>
      <Fundo img="fundo/templo.jpg" escuro={0.65} />
      <Faixa topo={`${hora(e.t)} · CHEGOU AO DISCO`} titulo={`${nomeDe(e)} sai da forja`} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        {q > 16 && q < 44 && <path d="M930,0 L820,190 L880,196 L690,330 L745,338 L615,470" fill="none" stroke="#fff6b0" strokeWidth={13} strokeLinejoin="round" />}
        <circle cx={600} cy={430} r={interpolate(q, [24, 70], [20, 260], preso)} fill="none" stroke={OURO} strokeWidth={6} opacity={interpolate(q, [24, 70], [0.9, 0], preso)} />
        <g transform={`translate(560,400) rotate(-35) scale(${s * 2.2})`}><Arma nome={nomeDe(e)} /></g>
        <Nome x={600} y={580} m={e.modelo} />
      </svg>
      <AbsoluteFill style={{ background: "#fff", opacity: clarao }} />
    </AbsoluteFill>
  );
};

const Tartaro: React.FC<{ e: Evento }> = ({ e }) => {
  const q = useCurrentFrame(), y = interpolate(q, [0, 45], [180, 420], preso);
  return (
    <AbsoluteFill>
      <Fundo img="fundo/tartaro-lava.jpg" escuro={0.45} />
      <Faixa topo={`${hora(e.t)} · BANIDO`} titulo={`${nomeDe(e)} acorrentada no Tártaro`} cor={SANGUE} />
      <svg viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute" }}>
        <g transform={`translate(520,${y}) rotate(-8) scale(2)`}><Arma nome={nomeDe(e)} /></g>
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
