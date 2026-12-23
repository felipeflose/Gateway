import React from "react";
import { LINHA, PX, SANS } from "../mito/Palco";
import { Braco, Heroi, type Atuacao, type Traje } from "../mito/oficios/Heroi";
import { TRAJES, trajeDo } from "../mito/oficios/rostos";
import { corDaApp } from "../mito/oficios/pecas";
import { Fogo, NaMao, Prometeu, corDe } from "../mito/prometeu/Lutadores";
import { armaDe, type Arma } from "../mito/prometeu/dados";
import { NOMES } from "../mito/dados";
import { tamanhoPorParams, perfil } from "./avatares";

// Quem anda na Fila de IA são os AGENTES; o modelo é a arma na mão deles (pedido do Felipe, 17/12/2026).
// Guardião pega a arma com o Prometeu e só depois entra na fila do Cérbero. App (Falador, Investigador…) ainda escolhe
// o próprio modelo: o semideus dela já chega armado e passa direto, para a cena não contar o que não aconteceu.

export type Agente = { id: string; nome: string; guardiao: boolean };

// Missão de cada um, curta, para o crachá na fila (pedido do Felipe, 18/12/2026: "nome do agente e a missão dele").
// Tirada do domínio de cada agente no Panteão (gateway/panteao.py).
export const MISSAO: Record<string, string> = {
  cerbero: "guarda a fila", odisseu: "refina os cards", atlas: "sustenta a esteira", hestia: "cuida do SSD",
  egide: "defende o código", hermes: "leva as mensagens", prometeu: "entrega as LLMs", argos: "vigia as apps",
  mnemosine: "guarda o catálogo", nemesis: "audita tudo", jano: "guarda a porta da prod", arquimedes: "desenha a arquitetura",
  demeter: "cuida dos bancos", socrates: "cobra os KPIs", olimpo: "decide no Olimpo", semideuses: "ajuda as apps",
  "app:falador": "faz os vídeos", "app:investigador": "investiga os vídeos",
};
export const missaoDe = (id: string) => MISSAO[id] ?? "trabalha para a app";
type TarefaDaFila = { app?: string; category?: string; caller?: string };

const APELIDO: Record<string, string> = { sdlc: "atlas", semideus: "semideuses", prometeu_arena: "prometeu", garimpo: "prometeu", ficha_tecnica: "prometeu", model_cards: "prometeu", provas_codigo: "prometeu" };
const guardiaoDe = (s?: string) => {
  const k = String(s || "").toLowerCase(), id = APELIDO[k] ?? k;
  return id in TRAJES || id === "cerbero" ? id : "";
};
const maiuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function agenteDe(t: TarefaDaFila): Agente {
  const app = t.app || "", id = guardiaoDe(t.caller) || guardiaoDe(t.category);
  if (id) return { id, nome: id === "semideuses" ? "Semideus" : NOMES[id] ?? maiuscula(id), guardiao: true };
  if (app && app !== "admin") return { id: `app:${app}`, nome: maiuscula(app), guardiao: false };
  const c = t.category || "gateway";
  return { id: `app:${c}`, nome: maiuscula(c), guardiao: false };
}

export const trajeDoAgente = (id: string): Traje =>
  id.startsWith("app:") ? { manto: corDaApp(id.slice(4)), cabelo: "#1d1d2b", cabeca: "elmo", tunica: "#e0e7ff" }
    : id === "cerbero" ? { manto: "#4c1d95", cabelo: "#1d1d2b", cabeca: "elmo" } : trajeDo(id);

/** modelo → arma, pelo placar da arena do Prometeu. Sem placar, a família decide (só o desenho; o nome do modelo é real). */
export type ArmaReal = { arma: Arma; nome: string };
export function armasDaArena(raw: any): Record<string, ArmaReal> {
  const r: Record<string, ArmaReal> = {};
  for (const p of Array.isArray(raw?.placar) ? raw.placar : []) {
    const nome = String(p?.arma?.nome || "").split(" · ")[0];
    if (p?.model && nome) r[p.model] = { arma: armaDe(nome), nome };
  }
  return r;
}
export const armaDoModelo = (model: string, mapa?: Record<string, ArmaReal>): ArmaReal =>
  mapa?.[model] ?? { arma: /embed|whisper/.test(model) ? "cajado" : "espada", nome: "" };

/** A arma, do tamanho do modelo: 0.5B é pequena, 14B é enorme. Punho em 0,0. */
export const ArmaLLM: React.FC<{ model: string; mapa?: Record<string, ArmaReal>; f: number; s?: number }> = ({ model, mapa, f, s = 1 }) => {
  const k = tamanhoPorParams(perfil(model).params) * s;
  return <g transform={`scale(${k})`}><NaMao a={armaDoModelo(model, mapa).arma} f={f} puxa={0} /><circle cy={2} r={6} fill={corDe(model)} stroke={LINHA} strokeWidth={2.5} /></g>;
};

export const ESC_AGENTE = 0.5;          // ~125 de altura na cena

export const FiguraAgente: React.FC<{ id: string; f: number; a: Atuacao; naMao?: React.ReactNode; nasCostas?: React.ReactNode }> = ({ id, f, a, naMao, nasCostas }) => (
  <Heroi f={f} tr={trajeDoAgente(id)} a={a} naMao={naMao} atras={nasCostas ? <g transform="translate(-30 -96) rotate(-32)">{nasCostas}</g> : undefined} />
);

/** O que ele faz enquanto espera a vez (k = quadro no ciclo de 170; age nos primeiros 60). */
export function esperando(id: string, k: number, f: number): Partial<Atuacao> {
  const s = Math.sin, jeito = Array.from(id).reduce((n, c) => n + c.charCodeAt(0), 0) % 4;
  if (k >= 60) return {};
  if (jeito === 0) return { mao: { x: 62, y: -150 - s((k / 60) * Math.PI) * 46 }, olhar: 1, testa: 0.6 };                    // confere a arma no alto
  if (jeito === 1) return { maoE: { x: -14, y: -176 }, testa: -0.5, olhar: s(k / 14) };                                       // coça a barba e pensa
  if (jeito === 2) return { olhar: s(k / 9), testa: 0.8, inclina: s(k / 9) * 3 };                                             // olha em volta
  return { boca: 0.4 + Math.abs(s(f / 4)) * 0.4, maoE: { x: -76, y: -128 + s(k / 5) * 12 } };                                  // puxa conversa
}

// ---------------------------------------------------------------- o agente trabalhando na oficina
type Pt = { x: number; y: number };
/** Mesma interface do `montar` dos bichinhos (costas, corpo, frente e mãos), com o agente inteiro e a arma nas costas. */
export function montarAgente(o: { id: string; model: string; mapa?: Record<string, ArmaReal>; f: number; x: number; chao: number; lean?: number; pulo?: number; maoD: Pt; maoE: Pt; olhar?: Pt; olhos?: string; boca?: number; /** tamanho: 1 = 250 de altura */ k?: number; semArma?: boolean }) {
  const K = o.k ?? 0.72;
  const tr = trajeDoAgente(o.id), pele = tr.pele ?? "#f1c9a0", lean = o.lean ?? 0, bx = o.x + lean * 0.5, chao = o.chao + (o.pulo ?? 0);
  const local = (q: Pt): Pt => ({ x: (q.x - bx) / K, y: (q.y - chao) / K }), tela = (q: Pt): Pt => ({ x: bx + q.x * K, y: chao + q.y * K });
  const braco = (om: Pt, alvo: Pt) => { const h = local(alvo), d = Math.hypot(h.x - om.x, h.y - om.y), e = Math.min(1.55, Math.max(1, (d + 2) / 110)); const L: [number, number] = [56 * e, 54 * e];
    const r = Math.min(1, (L[0] + L[1] - 1) / (d || 1)); return { h, L, mao: tela({ x: om.x + (h.x - om.x) * r, y: om.y + (h.y - om.y) * r }) }; };
  const OD = { x: 40, y: -148 }, OE = { x: -38, y: -147 }, d = braco(OD, o.maoD), e = braco(OE, o.maoE);
  const olhar = o.olhar ? Math.max(-1, Math.min(1, (o.olhar.x - bx) / 90)) : 1, susto = o.olhos === "susto";
  const emCena = (n: React.ReactNode) => <g transform={`translate(${bx} ${chao}) scale(${K})`}>{n}</g>;
  return {
    maoD: d.mao, maoE: e.mao,
    costas: emCena(<g>
      {o.semArma ? null : <g transform="translate(-30 -124) rotate(-24)"><circle cy={-54} r={40 + Math.sin(o.f / 9) * 4} fill={corDe(o.model)} opacity={0.2} /><ArmaLLM model={o.model} mapa={o.mapa} f={o.f} s={1.25} /></g>}
      <Braco o={OE} h={e.h} L={e.L} pele={pele} ouro={!tr.nu} />
    </g>),
    corpo: emCena(<Heroi f={o.f} tr={tr} semBracos a={{ mao: d.h, maoE: e.h, testa: susto ? 1.2 : -0.2, boca: o.boca ?? 0, inclina: lean * 0.08, olhar, dorme: o.olhos === "fechados" }} />),
    frente: emCena(<Braco o={OD} h={d.h} L={d.L} pele={pele} ouro={!tr.nu} />),
  };
}

// ---------------------------------------------------------------- a forja do Prometeu, no começo do caminho
export const FORJA = { x: 76, agente: 212 };   // x do Prometeu e de quem recebe a arma
/** Quadros da visita: chega, recebe a arma, agradece; depois vai para a fila. */
export const VISITA = { chega: 20, pega: 30, passa: 46, fim: 66 };
export const VISITA_MS = (VISITA.fim / 30) * 1000;

/** v = quadros desde que o agente começou a visita (-1: ninguém no balcão). */
export const Forja: React.FC<{ f: number; piso: number; v: number; filtro?: string; fora?: boolean }> = ({ f, piso, v, filtro, fora = false }) => {
  const dando = v >= VISITA.chega && v < VISITA.fim, t = Math.min(1, Math.max(0, (v - VISITA.pega) / (VISITA.passa - VISITA.pega)));
  const atende = v >= 0 && v < VISITA.fim;
  const a = { mao: dando ? { x: 62 + t * 46, y: -150 + t * 12 } : atende ? { x: 60, y: -120 } : { x: 54, y: -150 + Math.sin(f / 16) * 3 }, maoE: atende ? { x: -50, y: -96 } : { x: -46, y: -84 },
    testa: atende ? 0.6 : 0, boca: dando ? 0.3 + Math.abs(Math.sin(f / 4)) * 0.5 : 0, inclina: dando ? 4 : 0, olhar: 1, chama: atende ? 0 : 0.9, feliz: v > VISITA.passa && v < VISITA.fim };
  return (
    <g>
      {/* painel das armas na parede da forja */}
      <g transform={`translate(${FORJA.x - 4} ${piso - 224})`}>
        <rect x={-66} y={-34} width={132} height={62} rx={6} fill="#5a3214" stroke={LINHA} strokeWidth={3} />
        {(["adaga", "espada", "machado", "martelo", "lanca"] as Arma[]).map((k, j) => <g key={k} transform={`translate(${-50 + j * 25} 20) scale(${k === "lanca" ? 0.4 : 0.48})`}><NaMao a={k} f={0} puxa={0} /></g>)}
        <rect x={-50} y={-52} width={100} height={20} rx={5} fill="#dc2626" stroke={LINHA} strokeWidth={2.5} />
        <text y={-38} textAnchor="middle" fontFamily={PX} fontSize={9} fill="#fff">PROMETEU</text>
      </g>
      {/* braseiro */}
      <g transform={`translate(26 ${piso})`}><path d="M-18,-34 H18 L12,-18 H-12 Z" fill="#475569" stroke={LINHA} strokeWidth={3} /><path d="M-10,-18 L-15,0 M10,-18 L15,0" stroke={LINHA} strokeWidth={4} /><g transform="translate(0 -33)"><Fogo f={f} s={0.55 + (dando ? 0.2 : 0)} /></g></g>
      {/* `fora`: ele está na fila ou na máquina; um Prometeu só em cena */}
      {fora ? null : <g><ellipse cx={FORJA.x} cy={piso} rx={30} ry={5} fill="#000" opacity={0.18} />
      <g filter={filtro}><g transform={`translate(${FORJA.x} ${piso}) scale(0.56)`}><Prometeu f={f} a={a} /></g></g></g>}
    </g>
  );
};

/** A arma passando da mão dele para a do agente, na frente dos dois, com o nome do modelo em cima. */
export const Entrega: React.FC<{ f: number; piso: number; v: number; model: string; mapa?: Record<string, ArmaReal> }> = ({ f, piso, v, model, mapa }) => {
  if (v < VISITA.chega - 4 || v >= VISITA.fim) return null;
  const t = Math.min(1, Math.max(0, (v - VISITA.pega) / (VISITA.passa - VISITA.pega))), w = Math.max(96, model.length * 7.6 + 20);
  return (
    <g>
      {v >= VISITA.chega && v < VISITA.passa ? (
        <g transform={`translate(${FORJA.x + 36 + t * 64} ${piso - 80 - Math.sin(t * Math.PI) * 18})`}>
          <circle cy={-18} r={30 + Math.sin(f / 3) * 4} fill="#fbbf24" opacity={0.35} /><ArmaLLM model={model} mapa={mapa} f={f} s={0.6} />
        </g>
      ) : null}
      <g transform={`translate(${(FORJA.x + FORJA.agente) / 2 + 2} ${piso - 190})`}>
        <rect x={-w / 2} y={-13} width={w} height={22} rx={6} fill="#fffaf0" stroke={LINHA} strokeWidth={2.5} />
        <text y={3} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={12.5} fill={LINHA}>{model}</text>
      </g>
    </g>
  );
};
