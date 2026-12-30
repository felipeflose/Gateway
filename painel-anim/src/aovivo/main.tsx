// O Olimpo ao vivo (Felipe, 30/12/2026): todos os agentes num palco só, e cada linha do log vira um movimento, na
// ordem. A linha acesa no log é a que está acontecendo na cena. Clicar num agente abre a aba dele.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player } from "@remotion/player";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { MAPA_W, ondeEsta, Reino } from "./Reino";

type Evento = { id: number; ts: number; module: string; action: string; target: string | null; app: string | null; status: string | null; error: string | null };
type Fila = { model?: string; app?: string; category?: string; title?: string; duracao_s?: number } | null;
type Api = (path: string) => Promise<any>;
type Agente = { nome: string; aba: string };
const POR_ID = new Map<string, Agente>([
  ["zeus", { nome: "Zeus", aba: "zeus" }],
  ["olimpo", { nome: "Olimpo", aba: "olimpo" }],
  ["cerbero", { nome: "Cérbero", aba: "cerbero" }],
  ["prometeu", { nome: "Prometeu", aba: "prometeu" }],
  ["odisseu", { nome: "Odisseu", aba: "odisseu" }],
  ["atlas", { nome: "Atlas", aba: "atlas" }],
  ["socrates", { nome: "Sócrates", aba: "socrates" }],
  ["hestia", { nome: "Héstia", aba: "hestia" }],
  ["demeter", { nome: "Deméter", aba: "demeter" }],
  ["mnemosine", { nome: "Mnemosine", aba: "mnemosine" }],
  ["hermes", { nome: "Hermes", aba: "hermes" }],
  ["argos", { nome: "Argos", aba: "argos" }],
  ["egide", { nome: "Égide", aba: "egide" }],
  ["nemesis", { nome: "Nêmesis", aba: "nemesis" }],
  ["talos", { nome: "Talos", aba: "talos" }],
  ["hercules", { nome: "Hércules", aba: "hercules" }],
  ["cura", { nome: "Asclépio", aba: "cura" }],
  ["iris", { nome: "Íris", aba: "iris" }],
  ["arquimedes", { nome: "Arquimedes", aba: "arquimedes" }],
  ["jano", { nome: "Jano", aba: "jano" }],
  ["caronte", { nome: "Caronte", aba: "caronte" }],
  ["tartaro", { nome: "Tártaro", aba: "tartaro" }],
  ["investigador", { nome: "Perseu", aba: "apps" }],
  ["falador", { nome: "Orfeu", aba: "apps" }],
  ["pilulas", { nome: "Pégaso", aba: "apps" }],
  ["obsidian", { nome: "Dédalo", aba: "apps" }],
  ["semideus", { nome: "Semideuses", aba: "semideuses" }],
  ["gateway", { nome: "Quíron", aba: "overview" }],
]);
const NOMES = Object.fromEntries([...POR_ID].map(([id, a]) => [id, a.nome]));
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

const W = 1280, H = 720, FPS = 30, ESQ = MAPA_W;

const Palco: React.FC<{ fonte: () => { fila: Evento[]; ativo: Fila; caiu: string } }> = ({ fonte }) => {
  const q = useCurrentFrame();
  const estado = React.useRef<{ feitos: Evento[]; atual: Evento | null; desde: number; dura: number; modelo: string }>({ feitos: [], atual: null, desde: 0, dura: 36, modelo: "" });
  const { fila, ativo, caiu } = fonte(), s = estado.current;
  if (fila.length && (!s.atual || q - s.desde >= s.dura || q < s.desde)) {
    if (s.atual) s.feitos = [s.atual, ...s.feitos].slice(0, 30);
    s.atual = fila.shift()!; s.desde = q;
    const citado = String(s.atual.target || "").match(/[a-z0-9._-]+:[0-9][a-z0-9._-]*/i)?.[0];      // a arma da arena é a última que o log citou
    if (citado) s.modelo = citado;
    s.dura = fila.length > 40 ? 6 : fila.length > 15 ? 12 : fila.length > 5 ? 22 : 36;      // atrasou: passa mais rápido, sem pular linha
  }
  const e = s.atual, fase = q - s.desde, vivo = e && fase < Math.max(s.dura, 75);
  const de = e && vivo ? quemFaz(e) : "", para = e && vivo ? comQuem(e) : "", cor = e && ruim(e) ? "#ff6b5e" : "#ffd36b";
  // trabalha quem está na linha do log que acontece agora e quem tem tarefa rodando na fila; os outros ficam parados
  const dono = agenteDe(ativo?.app) || agenteDe(ativo?.category);
  const trabalhando = new Set([de, para, dono, ativo ? "cerbero" : "", ativo ? "prometeu" : "", ativo?.category === "sdlc" ? "atlas" : ""].filter(Boolean));
  const k = interpolate(fase, [0, Math.min(s.dura, 24)], [0, 1], { extrapolateRight: "clamp" });
  const linhas = e ? [e, ...s.feitos].slice(0, 25) : [];
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#1b1630 0%, #2b2140 55%, #3a2a22 100%)", fontFamily: "Palatino, Georgia, serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`}>
        <Reino nomes={NOMES} c={{ q, de, para, erro: Boolean(e && vivo && ruim(e)), fase: vivo ? fase : 999, ativo, naFila: dados.naFila, modeloDaArena: ativo?.model || estado.current.modelo, trabalhando,
          ir: (id) => (window as any).go?.(POR_ID.get(id)?.aba) }} />
        {para && de && (() => { const [x1, y1] = ondeEsta(de), [x2, y2] = ondeEsta(para), mx = (x1 + x2) / 2, my = Math.max(10, Math.min(y1, y2) - 90), t = k;
          const bx = (1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * mx + t * t * x2, by = (1 - t) * (1 - t) * y1 + 2 * (1 - t) * t * my + t * t * y2;
          return <g pointerEvents="none"><path d={`M${x1},${y1} Q${mx},${my} ${x2},${y2}`} fill="none" stroke={cor} strokeWidth={4} strokeDasharray="10 8" strokeDashoffset={-q * 2} opacity={0.9} /><circle cx={bx} cy={by} r={9} fill={cor} /><circle cx={bx} cy={by} r={17} fill={cor} opacity={0.3} /></g>; })()}
        {de && e && (() => { const [x, y] = ondeEsta(de), lx = Math.max(150, Math.min(ESQ - 150, x)), ly = Math.max(28, y - 108);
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
const dados = { fila: [] as Evento[], ativo: null as Fila, naFila: 0, caiu: "" };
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
    dados.naFila = Number(ai.waiting ?? (ai.queue || []).length) || 0;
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
