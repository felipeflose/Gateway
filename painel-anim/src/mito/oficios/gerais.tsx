import React from "react";
import { Cerbero } from "../../cerbero";
import { LINHA, SANS } from "../Palco";
import { entre, estala, fase, freia, suave } from "../cinema";
import { corNota, type Guardiao, type Semideus } from "../dados";
import { T, type Oficio, type Props } from "./CenaOficio";
import type { Traje } from "./Heroi";
import { obj, str, type Evento } from "./logs";
import { OFICIOS_A } from "./oficiosA";
import { OFICIOS_B } from "./oficiosB";
import { Ceu, Chamas, Coluna, corDaApp, curto, Interroga, L, Nuvem, OURO, Papiro, Rotulo, Templo } from "./pecas";

// As três cenas que mostram todo mundo: Panteão (guardiões), Semideuses (apps) e Olimpo (Zeus vendo o feed).
// Quem está em primeiro plano é quem aparece no evento do log.

export const OFICIOS: Record<string, Oficio> = { ...OFICIOS_A, ...OFICIOS_B };
const CHAO = 302;
const SOCRATES: Traje = { manto: "#b45309", cabelo: "#e5e7eb", barba: true, tunica: "#f3ead6" }, PROMETEU: Traje = { manto: "#ea580c", cabelo: "#5a3210", barba: true, cabeca: "diadema", nu: true };
const trajeDo = (id: string): Traje => OFICIOS[id]?.heroi ?? (id === "socrates" ? SOCRATES : id === "prometeu" ? PROMETEU : { manto: "#a16207", cabelo: "#4b3621", cabeca: "louro" });
const Tocha: React.FC<{ f: number }> = ({ f }) => <g {...L}><path d="M-6,30 L-9,-16 H9 L6,30 Z" fill="#7a4a20" /><g transform="translate(0 -14)"><Chamas f={f} s={0.7} /></g></g>;
const Raio: React.FC<{ f: number }> = ({ f }) => <g {...L} transform={`rotate(${18 + Math.sin(f / 3) * 4})`}><polygon points="8,-58 -20,4 -3,4 -12,56 22,-12 5,-12 20,-58" fill="#fde047" /></g>;

// ---------------------------------------------------------------- Panteão: o conselho no anfiteatro
const guardioes = (p: Props) => (obj(p.bruto).guardioes as Guardiao[] | undefined) ?? [];
const lugar = (k: number, n: number) => { const d = (k / Math.max(1, n - 1)) * 2 - 1; return { x: 810 + d * 432, y: 228 - Math.sqrt(1 - d * d * 0.9) * 124 }; };

/** O ciclope é o problema do log: cresce com a gravidade, cai só quando o log diz que resolveu. */
const Ciclope: React.FC<{ p: Props }> = ({ p }) => {
  const { f, m, e } = p;
  if (!e || m.ve <= 0) return null;
  const s = e.grave ? 1.12 : 0.92, q = m.ok ? m.pos : 0, leva = e.desfecho === "parceiro" ? m.sai * 520 : 0, bate = m.b >= 0 && m.b < 24 ? Math.sin(m.b * 1.4) * 8 * (1 - m.b / 24) : 0;
  return (
    <g transform={`translate(${entre(1330, 800, m.ve) + leva} ${CHAO + 2 - Math.abs(Math.sin(f / 7)) * 8 * (m.ve < 1 ? 1 : 0)}) rotate(${q * 84 + bate}) scale(${s})`} opacity={1 - Math.max(m.sai, fase(q, 0.85, 1) * 0.35)} {...L}>
      <ellipse cx={0} cy={2} rx={70} ry={9} fill="#000" opacity={0.25} stroke="none" />
      <g transform={`rotate(${Math.sin(f / 9) * 10 - 14} 52 -86)`}><path d="M52,-86 L88,-120" stroke={LINHA} strokeWidth={26} strokeLinecap="round" /><path d="M52,-86 L88,-120" stroke="#7fa08a" strokeWidth={18} strokeLinecap="round" /><path d="M84,-100 L104,-190 Q128,-196 122,-166 L96,-98 Z" fill="#7a4a20" /></g>
      <path d="M-34,0 V-30 H-8 V0 Z M8,0 V-30 H34 V0 Z" fill="#5f8270" /><path d="M-56,-26 C-70,-96 -40,-122 0,-122 C40,-122 70,-96 56,-26 Z" fill="#7fa08a" /><path d="M-54,-48 H54 L58,-22 H-58 Z" fill="#8a5a2b" />
      <path d="M-50,-92 L-74,-52" stroke={LINHA} strokeWidth={25} strokeLinecap="round" /><path d="M-50,-92 L-74,-52" stroke="#7fa08a" strokeWidth={17} strokeLinecap="round" />
      <path d="M-40,-118 C-48,-182 48,-182 40,-118 C30,-100 -30,-100 -40,-118 Z" fill="#8fb39b" /><path d="M-6,-170 l6,-26 l8,26 Z" fill="#f4e2b4" />
      {q > 0.4 ? <path d="M-12,-146 l24,14 M12,-146 l-24,14" strokeWidth={5} /> : <g><ellipse cy={-140} rx={19} ry={f % 110 < 5 ? 2 : 14} fill="#fff" />{f % 110 < 5 ? null : <circle cx={-6} cy={-139} r={7} fill="#b91c1c" />}<path d="M-24,-160 L20,-154" strokeWidth={6} strokeLinecap="round" /></g>}
      <path d="M-18,-116 Q0,-106 18,-116" fill="#5a0f1e" /><polygon points="-12,-115 -4,-113 -9,-124" fill="#fff" strokeWidth={1.6} /><polygon points="4,-113 12,-115 9,-124" fill="#fff" strokeWidth={1.6} />
      {q < 0.3 ? <Rotulo x={0} y={-66} texto={curto((e.app && e.app !== e.agente ? e.app : e.alvo.split(":").pop() ?? "").replace(/_/g, " ") || "problema", 22)} tam={13} /> : null}
    </g>
  );
};
const panteao: Oficio = {
  placa: "o conselho dos guardiões", ocioso: "O conselho está reunido. Esperando notícias dos guardiões.", zoom: 1.2,
  heroiDe: (e) => (e === null ? SOCRATES : e.agente === "cerbero" ? null : trajeDo(e.agente)),
  mao: ({ f, e }) => { const M = e ? OFICIOS[e.agente]?.mao : undefined; return M ? <M f={f} e={e} /> : <Tocha f={f} />; },
  voa: ({ f, e }) => { const V = e ? OFICIOS[e.agente]?.voa : undefined; return V && e?.agente !== "cerbero" ? <V f={f} e={e} /> : <g transform={`rotate(${f * 20})`}><Tocha f={f} /></g>; },
  alvo: () => ({ x: 800, y: 200 }),
  Fundo: ({ f }) => <g><Ceu id="pan-c" f={f} cores={["#1b1440", "#5b3a86", "#f0a868"]} estrelas={34} /><Nuvem x={((f * 0.3) % 1600) - 150} y={54} s={0.9} cor="#a78bfa" op={0.35} /></g>,
  Mundo: (p) => {
    const { f, m, e } = p, l = guardioes(p);
    return (
      <g>
        {[0, 1, 2].map((k) => <ellipse key={k} cx={800} cy={CHAO + 40} rx={560 - k * 80} ry={230 - k * 52} fill={["#b39a73", "#c9b088", "#dcc7a0"][k]} {...L} />)}
        <rect x={-100} y={CHAO - 10} width={1600} height={240} fill="#e8d6b0" {...L} /><ellipse cx={800} cy={CHAO + 18} rx={250} ry={22} fill="#d9a441" opacity={0.55} />
        {l.map((g, k) => {
          const q = lugar(k, l.length), eu = e?.agente === g.id, c = corNota(g.nota), b = p.m.varre > 0 ? Math.max(0, 1 - Math.abs(k / l.length - p.m.varre) * 8) : 0, s = 1 + (eu ? 0.22 + 0.05 * Math.sin(f / 5) : b * 0.15);
          return (
            <g key={g.id} transform={`translate(${q.x} ${q.y}) scale(${s})`} {...L}>
              {eu ? <circle cy={-12} r={44} fill="#fde68a" opacity={0.45} stroke="none" /> : null}
              <path d="M-20,34 V18 H20 V34 Z" fill="#efe6d6" /><circle r={25} cy={-6} fill="#fffaf0" /><circle r={25} cy={-6} fill="none" stroke={c} strokeWidth={5} />
              <text y={4} textAnchor="middle" fontSize={26} stroke="none">{g.icone}</text>{g.pausado ? <text x={22} y={-24} fontFamily={SANS} fontWeight={900} fontSize={14} fill="#e2e8f0">Z</text> : null}
              <Rotulo x={0} y={30} texto={g.nome} tam={11} />
            </g>
          );
        })}
        <Ciclope p={p} />
        {e && e.desfecho !== "ronda" && m.mal > 0.4 ? <Interroga p={{ x: 722, y: 150 }} f={f} /> : null}
      </g>
    );
  },
  Frente: (p) => <g>
    {p.e?.agente === "cerbero" ? <g transform={`translate(${138 + (p.t > T.age ? Math.sin(Math.PI * fase(p.t, T.age, T.bate + 24)) * 34 : 0)} 322) scale(1.24)`}><Cerbero f={p.f} tp={99} pose={p.m.ok && p.m.b > 30 ? "feliz" : p.t > T.age && p.m.b < 30 ? "susto" : "normal"} placa={{ cor: "#64748b", texto: "", esc: 0.0001, bal: 0 }} /></g>
      : <g><rect x={-30} y={308} width={310} height={30} fill="#cdb78d" {...L} /><rect x={-30} y={299} width={324} height={14} rx={3} fill="#efe4cc" {...L} /></g>}
  </g>,
};

// ---------------------------------------------------------------- Semideuses: um herói por app
const HEROIS: Record<string, Traje> = {
  falador: { manto: "#db2777", cabelo: "#7c2d12", cabeca: "louro", tunica: "#fce7f3" }, investigador: { manto: "#4f46e5", cabelo: "#1d1d2b", cabeca: "elmo", tunica: "#e0e7ff" },
  pilulas: { manto: "#0d9488", cabelo: "#f8fafc", cabeca: "petaso", tunica: "#ccfbf1" }, "obsidian-graph": { manto: "#7c3aed", cabelo: "#94a3b8", barba: true, cabeca: "diadema", tunica: "#ede9fe" },
  gateway: { manto: "#a16207", cabelo: "#5a3210", barba: true, cabeca: "louro", nu: true, pele: "#e8b48a" }, "esteira-demo": { manto: "#dc2626", cabelo: "#a16207", cabeca: "diadema" },
};
const semideuses_ = (p: Props) => (obj(p.bruto).lista as Semideus[] | undefined) ?? [];
const xs = (k: number, n: number) => (n <= 1 ? 640 : 370 + (k * 620) / (n - 1)), FORJA = 1150;
const daLista = (p: Props) => Math.max(0, semideuses_(p).findIndex((s) => s.app === p.e?.app));
const prece = (e: Evento | null) => e?.tipo === "prece";

/** Hidra: uma cabeça por erro ativo da app. */
const Hidra: React.FC<{ x: number; n: number; p: Props }> = ({ x, n, p }) => {
  const { f, m } = p, c = Math.max(1, Math.min(5, n)), recua = m.b >= 0 ? Math.sin(Math.PI * fase(m.b, 0, 40)) : 0;
  return <g transform={`translate(${x} ${CHAO + 4 + (1 - m.ve) * 190 + m.sai * 190}) scale(${1 - recua * 0.12})`} {...L}>
    {Array.from({ length: c }, (_, k) => { const d = c === 1 ? 0.9 : k - (c - 1) / 2, hx = d * 72 + Math.sin(f / 12 + k * 1.7) * 9, hy = -168 + Math.abs(d) * 14 + recua * 34, cor = k % 2 ? "#4d7c0f" : "#65a30d"; return <g key={k}><path d={`M${d * 14},-10 C${d * 60},-60 ${d * 16},-100 ${hx},${hy}`} fill="none" stroke={LINHA} strokeWidth={27} strokeLinecap="round" /><path d={`M${d * 14},-10 C${d * 60},-60 ${d * 16},-100 ${hx},${hy}`} fill="none" stroke={cor} strokeWidth={19} strokeLinecap="round" /><g transform={`translate(${hx} ${hy}) scale(${d > 0 ? 1 : -1} 1)`}><path d="M-18,-14 Q4,-28 36,-6 L34,2 L8,4 L32,10 Q10,22 -14,12 Z" fill={cor} /><polygon points="22,1 28,1 25,8" fill="#fff" strokeWidth={1.4} /><circle cx={4} cy={-8} r={5} fill="#fde047" strokeWidth={2} /><path d="M-12,-14 l-8,-14 l14,6" fill="#365314" strokeWidth={2.4} /></g></g>; })}
    <path d="M-52,6 Q-44,-46 0,-46 Q44,-46 52,6 Z" fill="#4d7c0f" /><path d="M-22,-8 Q0,-22 22,-8" fill="none" stroke="#a3e635" strokeWidth={5} />
  </g>;
};
const semideuses: Oficio = {
  placa: "um herói por app", ocioso: "Os heróis estão a postos. Esperando notícias das apps.", zoom: 1.4,
  heroiDe: (e) => HEROIS[e?.app ?? ""] ?? HEROIS["esteira-demo"],
  mao: ({ f, e }) => (prece(e) ? <Papiro s={0.85} texto={curto(e!.alvo, 9)} cor={corDaApp(e!.app)} /> : <g {...L} transform={`rotate(${18 + Math.sin(f / 14) * 2})`}><line x1={0} y1={70} x2={0} y2={-66} strokeWidth={10} strokeLinecap="round" /><line x1={0} y1={70} x2={0} y2={-66} stroke="#b8863b" strokeWidth={5} strokeLinecap="round" /><polygon points="0,-104 12,-70 0,-60 -12,-70" fill="#e2e8f0" /></g>),
  voa: ({ f, e }) => (prece(e) ? <Papiro giro={f * 14} s={0.85} texto={curto(e!.alvo, 9)} cor={corDaApp(e!.app)} /> : <g {...L} transform="rotate(84)"><line x1={0} y1={64} x2={0} y2={-50} strokeWidth={9} strokeLinecap="round" /><line x1={0} y1={64} x2={0} y2={-50} stroke="#b8863b" strokeWidth={4} /><polygon points="0,-84 11,-52 0,-44 -11,-52" fill="#e2e8f0" /></g>),
  alvo: (p) => (prece(p.e) ? { x: FORJA, y: 226 } : { x: xs(daLista(p), semideuses_(p).length), y: 206 }),
  Fundo: (p) => { const mau = semideuses_(p).some((s) => s.status === "critico"); return <g><Ceu id="sem-c" f={p.f} cores={mau ? ["#27314f", "#6b7fa8", "#f2c59a"] : ["#3a8fc9", "#b5e3f5", "#fdf0d0"]} /><path d="M-60,330 Q200,150 480,236 T980,180 T1400,250 V420 H-60 Z" fill="#6f9a5c" />{[0, 1, 2].map((k) => <Nuvem key={k} x={((k * 560 + p.f * (0.25 + k * 0.08)) % 1700) - 180} y={46 + k * 26} s={0.9} cor={mau ? "#aab4cc" : "#fff"} op={0.8} />)}</g>; },
  Mundo: (p) => {
    const { f, m, e } = p, l = semideuses_(p), i = daLista(p), luta = e !== null && e.desfecho !== "ronda" && !prece(e), forja = prece(e) && m.b >= 0, pronto = forja && e!.desfecho === "resolvido", queima = forja && e!.desfecho === "falhou";
    return (
      <g>
        <path d={`M-100,${CHAO - 16} Q500,${CHAO - 32} 1500,${CHAO - 14} V500 H-100 Z`} fill="#9cc069" {...L} /><path d={`M300,${CHAO + 14} Q760,${CHAO - 6} ${FORJA},${CHAO + 8}`} stroke="#e8d6b0" strokeWidth={15} fill="none" strokeLinecap="round" />
        {luta && l[i] && m.ve > 0.02 && m.sai < 0.98 ? <Hidra x={xs(i, l.length)} n={l[i].erros} p={p} /> : null}
        {l.map((s, k) => { const x = xs(k, l.length), eu = luta && k === i, b = p.m.varre > 0 ? Math.max(0, 1 - Math.abs(x - entre(330, 1100, p.m.varre)) / 90) : 0; return (
          <g key={s.app}><Templo x={x} y={CHAO - 14 + Math.sin(f / 2.2) * (eu ? m.mal * 2 : 0)} s={0.98 + b * 0.12} cor={corDaApp(s.app)} aceso={s.status !== "critico"} f={f} />
            <Rotulo x={x} y={CHAO + 4} texto={s.app} tam={11} /><g transform={`translate(${x} ${CHAO - 128})`} {...L} strokeWidth={2.6}><circle r={13} fill={s.status === "ok" ? "#22c55e" : s.status === "critico" ? "#ef4444" : "#f59e0b"} /><text y={5} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={14} fill="#fff" stroke="none">{s.erros > 0 ? s.erros : s.status === "ok" ? "✓" : "!"}</text></g></g>); })}
        {/* a forja de Hefesto é a esteira SDLC: recebe as preces que viram card */}
        <g transform={`translate(${FORJA} ${CHAO})`} {...L}><path d="M-80,0 V-104 Q0,-170 80,-104 V0 Z" fill="#78716c" /><path d="M-52,0 V-78 Q0,-124 52,-78 V0 Z" fill="#1c0f0a" /><g transform={`translate(0 -2) scale(${1.1 + (forja ? 0.5 * Math.exp(-m.b / 30) : 0)})`}><Chamas f={f} /></g><path d="M-30,0 V-14 H-38 Q-44,-30 -20,-30 H34 L44,-22 L26,-14 H22 V0 Z" fill="#475569" /><Rotulo x={0} y={-156} texto="esteira SDLC" tam={13} /></g>
        {forja && m.sai < 1 ? <g opacity={1 - m.sai} transform={`translate(${FORJA} ${CHAO - 48 - (pronto ? freia(fase(m.b, 10, 40)) * 62 : 0)})`}>{pronto ? <g><circle r={44} fill="#fde68a" opacity={0.5} /><polygon points="0,-28 8,-8 29,-8 12,5 18,26 0,13 -18,26 -12,5 -29,-8 -8,-8" fill={OURO} {...L} transform={`scale(${estala(fase(m.b, 10, 30))})`} /></g> : <Papiro s={1} giro={queima ? Math.sin(f / 4) * 16 : 0} texto={curto(e!.alvo, 9)} cor="#b3243f" />}{queima ? <g transform="translate(0 14)"><Chamas f={f} s={0.8} /></g> : null}</g> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Olimpo: Zeus vê quem acabou de agir
const posO = (k: number) => ({ x: 420 + (k % 7) * 130 + (k < 7 ? 0 : 60), y: k < 7 ? 116 : 232 });
const quemO = (p: Props) => guardioes(p).findIndex((g) => g.id === p.e?.agente);
const olimpo: Oficio = {
  placa: "vê tudo o que os guardiões fazem", ocioso: "Zeus está no Olimpo. Esperando notícias dos guardiões.", zoom: 1.7, seloEm: { x: 0, y: 62 },
  heroi: { manto: "#b45309", cabelo: "#f1f5f9", barba: true, nu: true, cabeca: "louro" }, mao: Raio, voa: Raio,
  alvo: (p) => { const k = quemO(p); return k < 0 ? { x: 800, y: 170 } : posO(k); },
  Fundo: ({ f }) => <g><Ceu id="oli-c" f={f} cores={["#3b6fb8", "#a9d3f2", "#ffe9c2"]} />{[0, 1, 2].map((k) => <g key={k} opacity={0.5}><Coluna x={560 + k * 280} y={400} h={360} w={50} /></g>)}</g>,
  Mundo: (p) => {
    const { f, m, e } = p, l = guardioes(p), i = quemO(p), ev = e !== null && e.desfecho !== "ronda";
    return (
      <g>
        {[0, 1, 2, 3, 4, 5, 6, 7].map((k) => <Nuvem key={k} x={300 + k * 150 + Math.sin(f / 40 + k) * 12} y={322 + (k % 2) * 12} s={1.7} />)}
        {l.slice(0, 14).map((g, k) => { const q = posO(k), eu = ev && k === i, tr = eu && m.b < 0 ? m.ve * Math.sin(f / 2) * 2.4 : 0, s = eu ? 1 + m.ve * 0.16 * (1 - m.sai) : 1; return (
          <g key={g.id} transform={`translate(${q.x + tr} ${q.y + Math.sin(f / 25 + k) * 4}) scale(${s})`} {...L}>
            <Nuvem x={0} y={34} s={0.62} />{eu && m.b >= 0 ? <circle r={46 + Math.sin(f / 4) * 3} fill="#fde047" opacity={0.45 * (1 - m.sai)} stroke="none" /> : null}
            <circle r={31} fill="#fffaf0" /><circle r={31} fill="none" stroke={corNota(g.nota)} strokeWidth={5.5} /><text y={11} textAnchor="middle" fontSize={30} stroke="none">{g.icone}</text>
            {g.delegacoes > 0 ? <g transform="translate(-25 -23)"><circle r={11} fill="#1d4ed8" strokeWidth={2} /><text y={4.5} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={12} fill="#fff" stroke="none">{g.delegacoes}</text></g> : null}{g.pausado ? <text x={26} y={-20} fontFamily={SANS} fontWeight={900} fontSize={14} fill={LINHA} stroke="none">Z</text> : null}<Rotulo x={0} y={44} texto={g.nome} tam={11} />
            {eu && m.mal > 0.3 && m.b < 0 ? <Interroga p={{ x: 34, y: -34 }} f={f} /> : null}
          </g>); })}
        {p.m.varre > 0 ? <circle cx={entre(420, 1240, p.m.varre)} cy={174} r={60} fill="#fff" opacity={0.18 * suave(1)} /> : null}
      </g>
    );
  },
};

export const GERAIS = { panteao, semideuses, olimpo };
export const nomeDoEvento = (gs: Guardiao[]) => (e: Evento) => gs.find((g) => g.id === e.agente)?.nome ?? (e.agente === "semideus" ? "Semideuses" : str(e.agente) || "Panteão");
