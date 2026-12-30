// O Olimpo ao vivo (Felipe, 30/12/2026): todos os agentes num palco só, e cada linha do log vira um movimento, na
// ordem. A linha acesa no log é a que está acontecendo na cena. Clicar num agente abre a aba dele.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player } from "@remotion/player";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { Deus, type Atributo, type Coroa } from "../mito/Deus";
import { Prometeu } from "../mito/prometeu/Lutadores";

type Evento = { id: number; ts: number; module: string; action: string; target: string | null; app: string | null; status: string | null; error: string | null };
type Fila = { model?: string; app?: string; category?: string; title?: string; duracao_s?: number } | null;
type Api = (path: string) => Promise<any>;
type Agente = { id: string; nome: string; toga: string; atributo: Atributo; coroa?: Coroa; barba?: boolean; aba: string };

const A = (id: string, nome: string, toga: string, atributo: Atributo, aba = id, mais: Partial<Agente> = {}): Agente => ({ id, nome, toga, atributo, aba, ...mais });
const AGENTES: Agente[] = [
  A("zeus", "Zeus", "#f2c94c", "raio", "zeus", { coroa: "raios", barba: true }), A("olimpo", "Olimpo", "#c9b037", "globo", "olimpo", { coroa: "estrelas" }),
  A("cerbero", "Cérbero", "#7c2d2d", "tocha", "cerbero", { barba: true }), A("prometeu", "Prometeu", "#dc2626", "tocha"),
  A("odisseu", "Odisseu", "#2f6f8f", "bussola", "odisseu", { barba: true }), A("atlas", "Atlas", "#8a5a33", "globo", "atlas", { barba: true }),
  A("socrates", "Sócrates", "#e7e0cd", "pergaminho", "socrates", { barba: true }),
  A("hestia", "Héstia", "#d97706", "tocha", "hestia"), A("demeter", "Deméter", "#65a30d", "trigo"), A("mnemosine", "Mnemosine", "#7c6fb0", "pergaminho", "mnemosine", { coroa: "estrelas" }),
  A("hermes", "Hermes", "#38a3a5", "caduceu"), A("argos", "Argos", "#4d7c5f", "lanterna"), A("egide", "Égide", "#64748b", "escudo"), A("nemesis", "Nêmesis", "#6b2d5c", "balanca"),
  A("talos", "Talos", "#a16207", "escudo"), A("hercules", "Hércules", "#b45309", "nenhum", "hercules", { barba: true }), A("cura", "Asclépio", "#e2f0e4", "caduceu", "cura", { barba: true }),
  A("iris", "Íris", "#db6fa8", "lira"), A("arquimedes", "Arquimedes", "#4a6fa5", "compasso", "arquimedes", { barba: true }), A("jano", "Jano", "#57534e", "lanterna"), A("caronte", "Caronte", "#3f3f55", "lanterna"),
  A("tartaro", "Tártaro", "#3b1414", "tocha"), A("investigador", "Perseu", "#8b7bb8", "escudo", "apps"), A("falador", "Orfeu", "#c2726a", "lira", "apps"),
  A("pilulas", "Pégaso", "#93c5fd", "nenhum", "apps"), A("obsidian", "Dédalo", "#374151", "compasso", "apps"), A("semideus", "Semideuses", "#b08d57", "escudo", "semideuses"),
  A("gateway", "Quíron", "#94846a", "pergaminho", "overview", { barba: true }),
];
const POR_ID = new Map(AGENTES.map((a) => [a.id, a]));
const APELIDO: Record<string, string> = { ai: "cerbero", core: "hestia", catalog: "mnemosine", jira: "odisseu", whatsapp: "hermes", procs: "argos", sdlc: "atlas", http: "gateway", perseu: "investigador",
  asclepio: "cura", videos: "falador", orfeu: "falador", "obsidian-graph": "obsidian", mac: "talos", mem: "talos", disk: "hestia" };
const agenteDe = (s: string | null | undefined): string => { const k = String(s || "").toLowerCase(), v = APELIDO[k] || k; return POR_ID.has(v) ? v : ""; };
const quemFaz = (e: Evento) => agenteDe(e.module) || "gateway";
/** Com quem: o primeiro agente citado no alvo; senão a app que pediu. */
const comQuem = (e: Evento) => {
  const de = quemFaz(e);
  for (const p of String(e.target || "").toLowerCase().split(/[^a-z0-9-]+/)) { const a = agenteDe(p); if (a && a !== de) return a; }
  const app = agenteDe(e.app); return app && app !== de ? app : "";
};
const ruim = (e: Evento) => /erro|error|fail|negad|denied/i.test(String(e.status || ""));
const hora = (t: number) => new Date(t * 1000).toLocaleTimeString("pt-BR");
const corta = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

const W = 1280, H = 720, FPS = 30, COLS = 7, ESQ = 880;
const lugar = (id: string): [number, number] => { const i = AGENTES.findIndex((a) => a.id === id); return [64 + (i % COLS) * 125, 172 + Math.floor(i / COLS) * 160]; };

const Palco: React.FC<{ fonte: () => { fila: Evento[]; ativo: Fila; caiu: string } }> = ({ fonte }) => {
  const q = useCurrentFrame();
  const estado = React.useRef<{ feitos: Evento[]; atual: Evento | null; desde: number; dura: number }>({ feitos: [], atual: null, desde: 0, dura: 36 });
  const { fila, ativo, caiu } = fonte(), s = estado.current;
  if (fila.length && (!s.atual || q - s.desde >= s.dura || q < s.desde)) {
    if (s.atual) s.feitos = [s.atual, ...s.feitos].slice(0, 30);
    s.atual = fila.shift()!; s.desde = q;
    s.dura = fila.length > 40 ? 6 : fila.length > 15 ? 12 : fila.length > 5 ? 22 : 36;      // atrasou: passa mais rápido, sem pular linha
  }
  const e = s.atual, fase = q - s.desde, vivo = e && fase < Math.max(s.dura, 75);
  const de = e && vivo ? quemFaz(e) : "", para = e && vivo ? comQuem(e) : "", cor = e && ruim(e) ? "#ff6b5e" : "#ffd36b";
  const k = interpolate(fase, [0, Math.min(s.dura, 24)], [0, 1], { extrapolateRight: "clamp" });
  const linhas = e ? [e, ...s.feitos].slice(0, 25) : [];
  const trab = agenteDe(ativo?.app) || agenteDe(ativo?.category);
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#1b1630 0%, #2b2140 55%, #3a2a22 100%)", fontFamily: "Palatino, Georgia, serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`}>
        {Array.from({ length: 50 }, (_, i) => <circle key={i} cx={(i * 173) % ESQ} cy={(i * 97) % H} r={1 + (i % 3) / 2} fill="#fff" opacity={0.15 + 0.2 * Math.abs(Math.sin(q / 30 + i))} />)}
        {para && de && (() => { const [x1, y1] = lugar(de), [x2, y2] = lugar(para), mx = (x1 + x2) / 2, my = Math.min(y1, y2) - 120, t = k;
          const bx = (1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * mx + t * t * x2, by = (1 - t) * (1 - t) * (y1 - 60) + 2 * (1 - t) * t * my + t * t * (y2 - 60);
          return <g><path d={`M${x1},${y1 - 60} Q${mx},${my} ${x2},${y2 - 60}`} fill="none" stroke={cor} strokeWidth={4} strokeDasharray="10 8" strokeDashoffset={-q * 2} opacity={0.85} /><circle cx={bx} cy={by} r={9} fill={cor} /><circle cx={bx} cy={by} r={17} fill={cor} opacity={0.3} /></g>; })()}
        {AGENTES.map((a, i) => {
          const [x, y] = lugar(a.id), faz = a.id === de, recebe = a.id === para && k > 0.9, trabalha = a.id === "cerbero" ? Boolean(ativo) : a.id === trab;
          const pose = faz ? (e && ruim(e) ? "erguendo" : "apontando") : recebe ? "festa" : trabalha ? "tocando" : "parado";
          return (
            <g key={a.id} style={{ cursor: "pointer" }} onClick={() => (window as any).go?.(a.aba)}>
              <ellipse cx={x} cy={y + 2} rx={faz || recebe ? 52 : 38} ry={9} fill={faz || recebe ? cor : "#000"} opacity={faz || recebe ? 0.55 : 0.35} />
              <rect x={x - 58} y={y - 124} width={116} height={148} fill="transparent" />
              <g transform={`translate(${x},${y}) scale(${faz || recebe ? 0.52 : 0.44})`} opacity={faz || recebe || trabalha ? 1 : 0.62}>
                {a.id === "prometeu"
                  ? <g transform="scale(.82)"><Prometeu f={q} a={{ mao: { x: faz ? 150 : 96, y: -196 }, maoE: { x: -70, y: -92 }, testa: 0, boca: faz ? 0.6 : 0, inclina: 0, olhar: 1, chama: 1 }} /></g>
                  : <Deus f={q + i * 17} pose={pose as any} atributo={a.atributo} toga={a.toga} coroa={a.coroa || "louro"} barba={a.barba} olhos={faz && e && ruim(e) ? "susto" : "abertos"} />}
              </g>
              <text x={x} y={y + 20} textAnchor="middle" fontSize={14} fontWeight={700} fill={faz || recebe ? cor : "#e9ddc0"} stroke="#120c06" strokeWidth={4} paintOrder="stroke">{a.nome}</text>
              {trabalha && <circle cx={x + 34} cy={y - 100} r={6} fill="#5ee38a" opacity={0.5 + 0.5 * Math.abs(Math.sin(q / 6))} />}
            </g>
          );
        })}
        {de && e && (() => { const [x, y] = lugar(de), lx = Math.max(150, Math.min(ESQ - 150, x)), ly = y - 158;
          return <g pointerEvents="none"><rect x={lx - 145} y={ly} width={290} height={40} rx={9} fill="#f4e7c5" stroke={cor} strokeWidth={3} />
            <text x={lx} y={ly + 16} textAnchor="middle" fontSize={13} fontWeight={800} fill="#1b1408">{corta(e.action, 36)}</text>
            <text x={lx} y={ly + 32} textAnchor="middle" fontSize={11.5} fill="#1b1408">{corta(e.error || e.target || e.app || "", 44)}</text></g>; })()}
        <rect x={ESQ} y={0} width={W - ESQ} height={H} fill="#0c0910" opacity={0.92} />
        <text x={ESQ + 16} y={28} fontSize={17} fontWeight={800} fill="#e8b84b">📜 LOG · {fila.length ? `${fila.length} na frente` : "em dia"}</text>
        {linhas.map((l, i) => { const y = 54 + i * 26, mau = ruim(l); return (
          <g key={l.id} opacity={i ? Math.max(0.35, 1 - i * 0.03) : 1}>
            {i === 0 && <rect x={ESQ + 6} y={y - 16} width={W - ESQ - 12} height={25} rx={5} fill={mau ? "#7a2018" : "#5b4514"} />}
            <text x={ESQ + 14} y={y} fontSize={11} fontFamily="ui-monospace, Menlo, monospace" fill="#9b8f7a">{hora(l.ts)}</text>
            <text x={ESQ + 74} y={y} fontSize={11.5} fontWeight={700} fill={mau ? "#ff8b80" : "#e8b84b"}>{POR_ID.get(quemFaz(l))!.nome}</text>
            <text x={ESQ + 158} y={y} fontSize={11.5} fill={mau ? "#ffb4ad" : "#e9ddc0"}>{corta(`${l.action} ${l.action === l.target ? "" : l.target || ""}`, 38)}</text>
          </g>); })}
        <rect x={0} y={H - 34} width={ESQ} height={34} fill="#0c0910" opacity={0.85} />
        <text x={14} y={H - 12} fontSize={14} fill={caiu ? "#ff8b80" : "#e9ddc0"}>
          {caiu ? `sem ler o log: ${corta(caiu, 90)}` : ativo ? `🐺 na fila agora: ${ativo.model} · ${corta(String(ativo.title || ativo.category || ""), 55)} · pedido de ${ativo.app} · há ${ativo.duracao_s ?? "?"}s` : "🐺 fila de IA ociosa"}
        </text>
      </svg>
    </AbsoluteFill>
  );
};

// ---------- dados: lê o log pelo mesmo api() do painel, só com a aba à vista ----------
let casa: HTMLDivElement | null = null;
const dados = { fila: [] as Evento[], ativo: null as Fila, caiu: "" };
let ultimo = 0, lendo = false;

const ler = async (api: Api) => {
  if (lendo || document.hidden || !casa?.isConnected) return;
  lendo = true;
  try {
    const log = await api("/v1/audit?limit=" + (ultimo ? 500 : 100));
    const novos = (log.events as Evento[]).filter((e) => e.id > ultimo).reverse();
    if (novos.length) { dados.fila.push(...(ultimo ? novos : novos.slice(-12))); ultimo = novos[novos.length - 1].id; }
    const ai = await api("/v1/ai/status");
    dados.ativo = ai.active || ai.ativo || null;
    dados.caiu = "";
  } catch (err: any) { dados.caiu = String(err?.message || err); } finally { lendo = false; }
};

// O painel redesenha a aba a cada poucos segundos: a mesma caixa volta para o lugar, e a cena não recomeça.
export const por = (el: HTMLElement, api: Api) => {
  if (!casa) {
    casa = document.createElement("div");
    el.appendChild(casa);
    createRoot(casa).render(<Player component={Palco} inputProps={{ fonte: () => dados }} durationInFrames={FPS * 3600 * 12} fps={FPS} compositionWidth={W} compositionHeight={H}
      style={{ width: "100%" }} autoPlay loop clickToPlay={false} initiallyMuted numberOfSharedAudioTags={0} acknowledgeRemotionLicense />);
    setInterval(() => ler(api), 2000);
  } else if (casa.parentElement !== el) el.appendChild(casa);
  ler(api);
};
