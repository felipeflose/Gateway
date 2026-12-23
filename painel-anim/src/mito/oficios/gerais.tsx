import React from "react";
import { Cerbero } from "../../fila/cerbero";
import { LINHA, SANS } from "../Palco";
import { entre, fase, suave, type Pt } from "../cinema";
import { corNota, type Guardiao, type Semideus } from "../dados";
import { atuar, T, type Oficio, type Props } from "./CenaOficio";
import { Heroi, type Traje } from "./Heroi";
import { obj, type Evento } from "./logs";
import { OFICIOS_A } from "./oficiosA";
import { OFICIOS_B } from "./oficiosB";
import { Ceu, Chamas, Coluna, corDaApp, curto, Interroga, L, Nuvem, Papiro, Rotulo, Templo } from "./pecas";
import { Rosto, trajeDo } from "./rostos";
import { TITAS } from "./titas";

// As três cenas que mostram todo mundo: Panteão (guardiões), Semideuses (apps) e Olimpo (Zeus vendo o feed).
// Cada agente aparece com o próprio rosto, e quem age é quem está no evento do log. O ciclope é sempre "o problema".

export const OFICIOS: Record<string, Oficio> = { ...OFICIOS_A, ...OFICIOS_B, ...TITAS };
const CHAO = 302;
const Tocha: React.FC<{ f: number }> = ({ f }) => <g {...L}><path d="M-6,30 L-9,-16 H9 L6,30 Z" fill="#7a4a20" /><g transform="translate(0 -14)"><Chamas f={f} s={0.7} /></g></g>;
const Raio: React.FC<{ f: number }> = ({ f }) => <g {...L} transform={`rotate(${18 + Math.sin(f / 3) * 4})`}><polygon points="8,-58 -20,4 -3,4 -12,56 22,-12 5,-12 20,-58" fill="#fde047" /></g>;
const guardioes = (p: Props) => (obj(p.bruto).guardioes as Guardiao[] | undefined) ?? [];
const acao = (p: Props) => p.e !== null && p.e.desfecho !== "ronda";
/** Nome na base do busto, com a nota das metas na cor da borda. */
const Nome: React.FC<{ g: Guardiao; y: number }> = ({ g, y }) => <g transform={`translate(0 ${y})`}><rect x={-38} y={-8} width={76} height={17} rx={4} fill="#fffaf0" stroke={corNota(g.nota)} strokeWidth={3} /><text y={4.5} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={11.5} stroke="none" fill={LINHA}>{g.nome}</text></g>;

// ---------------------------------------------------------------- Panteão: o conselho no anfiteatro
const lugar = (k: number, n: number) => { const m = Math.ceil(n / 2), cima = k < m, i = cima ? k : k - m, q = cima ? m : n - m, d = q <= 1 ? 0 : (i / (q - 1)) * 2 - 1; return { x: 800 + d * (cima ? 420 : 368), y: (cima ? 84 : 164) + d * d * 16 }; };
const Ciclope: React.FC<{ p: Props; x?: number; tam?: number; nome?: string; de?: number }> = ({ p, x = 800, tam = 1, nome, de = 1330 }) => {
  const { f, m, e } = p;
  if (!e || m.ve <= 0) return null;
  const s = (e.grave ? 1.12 : 0.92) * tam, q = m.ok ? m.pos : 0, leva = e.desfecho === "parceiro" ? m.sai * 520 : 0, bate = m.b >= 0 && m.b < 24 ? Math.sin(m.b * 1.4) * 8 * (1 - m.b / 24) : 0;
  return (
    <g transform={`translate(${entre(de, x, m.ve) + leva} ${CHAO + 2 - Math.abs(Math.sin(f / 7)) * 8 * (m.ve < 1 ? 1 : 0)}) rotate(${q * 84 + bate}) scale(${s})`} opacity={1 - Math.max(m.sai, fase(q, 0.85, 1) * 0.35)} {...L}>
      <ellipse cx={0} cy={2} rx={70} ry={9} fill="#000" opacity={0.25} stroke="none" />
      <g transform={`rotate(${Math.sin(f / 9) * 10 - 14} 52 -86)`}><path d="M52,-86 L88,-120" stroke={LINHA} strokeWidth={26} strokeLinecap="round" /><path d="M52,-86 L88,-120" stroke="#7fa08a" strokeWidth={18} strokeLinecap="round" /><path d="M84,-100 L104,-190 Q128,-196 122,-166 L96,-98 Z" fill="#7a4a20" /></g>
      <path d="M-34,0 V-30 H-8 V0 Z M8,0 V-30 H34 V0 Z" fill="#5f8270" /><path d="M-56,-26 C-70,-96 -40,-122 0,-122 C40,-122 70,-96 56,-26 Z" fill="#7fa08a" /><path d="M-54,-48 H54 L58,-22 H-58 Z" fill="#8a5a2b" />
      <path d="M-50,-92 L-74,-52" stroke={LINHA} strokeWidth={25} strokeLinecap="round" /><path d="M-50,-92 L-74,-52" stroke="#7fa08a" strokeWidth={17} strokeLinecap="round" />
      <path d="M-40,-118 C-48,-182 48,-182 40,-118 C30,-100 -30,-100 -40,-118 Z" fill="#8fb39b" /><path d="M-6,-170 l6,-26 l8,26 Z" fill="#f4e2b4" />
      {q > 0.4 ? <path d="M-12,-146 l24,14 M12,-146 l-24,14" strokeWidth={5} /> : <g><ellipse cy={-140} rx={19} ry={f % 110 < 5 ? 2 : 14} fill="#fff" />{f % 110 < 5 ? null : <circle cx={-6} cy={-139} r={7} fill="#b91c1c" />}<path d="M-24,-160 L20,-154" strokeWidth={6} strokeLinecap="round" /></g>}
      <path d="M-18,-116 Q0,-106 18,-116" fill="#5a0f1e" /><polygon points="-12,-115 -4,-113 -9,-124" fill="#fff" strokeWidth={1.6} /><polygon points="4,-113 12,-115 9,-124" fill="#fff" strokeWidth={1.6} />
      {q < 0.3 ? <Rotulo x={0} y={-66} texto={nome ?? curto((e.app && e.app !== e.agente ? e.app : e.alvo.split(":").pop() ?? "").replace(/_/g, " ") || "problema", 22)} tam={13} /> : null}
    </g>
  );
};
const panteao: Oficio = {
  placa: "o conselho dos guardiões", ocioso: "O conselho está reunido. Esperando notícias dos guardiões.", zoom: 1,
  heroiDe: (e) => (e === null ? trajeDo("olimpo") : e.agente === "cerbero" ? null : trajeDo(e.agente)),
  mao: ({ f, e }) => { const M = e ? OFICIOS[e.agente]?.mao : undefined; return M ? <M f={f} e={e} /> : <Tocha f={f} />; },
  voa: ({ f, e }) => { const V = e ? OFICIOS[e.agente]?.voa : undefined; return V && e?.agente !== "cerbero" ? <V f={f} e={e} /> : <g transform={`rotate(${f * 20})`}><Tocha f={f} /></g>; },
  alvo: () => ({ x: 800, y: 170 }), seloEm: { x: 0, y: 32 },
  Fundo: ({ f }) => <g><Ceu id="pan-c" f={f} cores={["#1b1440", "#5b3a86", "#f0a868"]} estrelas={34} />{Array.from({ length: 9 }, (_, k) => <g key={k} opacity={0.55}><Coluna x={320 + k * 120} y={140} h={150} w={26} cor="#b79ad0" /></g>)}</g>,
  Mundo: (p) => {
    const { f, t, m, e } = p, l = guardioes(p), ac = acao(p), n = l.length, meio = Math.ceil(n / 2);
    const banco = (cima: boolean) => l.map((g, k) => {
      if (k < meio !== cima) return null;
      const q = lugar(k, n), eu = e?.agente === g.id, b = p.m.varre > 0 ? Math.max(0, 1 - Math.abs(k / n - p.m.varre) * 8) : 0;
      return (
        <g key={g.id} transform={`translate(${q.x} ${q.y})`} {...L}>
          <path d="M-35,46 V-30 Q0,-58 35,-30 V46 Z" fill={eu ? "#fde68a" : g.cor} fillOpacity={eu ? 0.9 : 0.55} strokeWidth={3} />
          {eu && ac ? <text y={14} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={11} fill={LINHA} stroke="none">em cena</text>
            : <g transform={`scale(${0.78 + b * 0.1})`}><Rosto id={g.id} f={f + k * 23} clip={`pan-${g.id}`} h={{ olhar: ac ? Math.max(-1, Math.min(1, (800 - q.x) / 200)) : Math.sin(f / 48 + k), testa: ac && m.mal > 0.3 ? 0.7 : 0, feliz: (ac && m.ok && m.b > 10 && t < T.recuo) || b > 0.5, dorme: g.pausado }} /></g>}
          <Nome g={g} y={50} />
        </g>
      );
    });
    return (
      <g>
        <path d={`M300,${CHAO} V126 Q800,86 1300,126 V${CHAO} Z`} fill="#b39a73" {...L} />{banco(true)}
        <path d={`M350,${CHAO} V210 Q800,176 1250,210 V${CHAO} Z`} fill="#d2bd93" {...L} />{banco(false)}
        <rect x={-100} y={CHAO - 46} width={1600} height={280} fill="#e8d6b0" {...L} /><ellipse cx={800} cy={CHAO + 6} rx={270} ry={24} fill="#d9a441" opacity={0.55} />
        <Ciclope p={p} tam={0.86} />
      </g>
    );
  },
  Frente: (p) => <g>
    {p.e?.agente === "cerbero" ? <g transform={`translate(${138 + (p.t > T.age ? Math.sin(Math.PI * fase(p.t, T.age, T.bate + 24)) * 34 : 0)} 322) scale(1.24)`}><Cerbero f={p.f} tp={99} pose={p.m.ok && p.m.b > 30 ? "feliz" : "normal"} late={p.t > T.age && p.m.b < 30} mira={0.8} placa={{ cor: "#64748b", texto: "", esc: 0.0001, bal: 0 }} /></g>
      : <g><rect x={-30} y={308} width={310} height={30} fill="#cdb78d" {...L} /><rect x={-30} y={299} width={324} height={14} rx={3} fill="#efe4cc" {...L} /></g>}
  </g>,
};

// ---------------------------------------------------------------- Semideuses: cada app é um templo com um herói na porta
const HEROIS: Record<string, Traje> = {
  falador: { manto: "#db2777", cabelo: "#7c2d12", cabeca: "louro", tunica: "#fce7f3" }, investigador: { manto: "#4f46e5", cabelo: "#1d1d2b", cabeca: "elmo", tunica: "#e0e7ff" },
  pilulas: { manto: "#0d9488", cabelo: "#a16207", cabeca: "petaso", tunica: "#ccfbf1" }, "obsidian-graph": { manto: "#7c3aed", cabelo: "#94a3b8", barba: true, cabeca: "diadema", tunica: "#ede9fe" },
  gateway: { manto: "#a16207", cabelo: "#5a3210", barba: true, cabeca: "louro", nu: true, pele: "#e8b48a" },
};
/** O problema do log em duas palavras, para caber no peito do ciclope. */
const PROBLEMA: Record<string, string> = { fila_app_acumulada: "fila parada", conexao_gateway_transitoria: "sem conexão", app_parada: "app parada", erros_log: "erros no log" };
const ehPrece = (e: Evento | null) => e?.tipo === "prece";
const lista = (p: Props) => ((obj(p.bruto).lista as Semideus[] | undefined) ?? []).filter((s) => s.app !== "esteira-demo");
const xs = (k: number, n: number) => (n <= 1 ? 560 : 150 + (k * 800) / (n - 1)), CARTEIRO = 1170;
const daLista = (p: Props) => Math.max(0, lista(p).findIndex((s) => s.app === p.e?.app));
const Lanca: React.FC = () => <g {...L}><line x1={0} y1={74} x2={0} y2={-70} strokeWidth={10} strokeLinecap="round" /><line x1={0} y1={74} x2={0} y2={-70} stroke="#b8863b" strokeWidth={5} strokeLinecap="round" /><polygon points="0,-110 13,-74 0,-62 -13,-74" fill="#e2e8f0" /></g>;
const semideuses: Oficio = {
  placa: "cada app tem um herói", ocioso: "Os heróis estão a postos. Esperando notícias das apps.", zoom: 1.42, seloEm: { x: 0, y: 40 }, heroiDe: () => null, Frente: () => null,
  alvo: (p) => { const x = xs(daLista(p), lista(p).length); return ehPrece(p.e) ? { x: entre(x, CARTEIRO, suave(fase(p.t, T.solta - 6, T.bate + 6))), y: 190 } : { x: x + 34, y: 190 }; },
  Fundo: (p) => <g><Ceu id="sem-c" f={p.f} cores={["#3a8fc9", "#b5e3f5", "#fdf0d0"]} /><path d="M-60,330 Q200,170 480,240 T980,200 T1400,250 V420 H-60 Z" fill="#7fae67" />{[0, 1, 2].map((k) => <Nuvem key={k} x={((k * 560 + p.f * (0.25 + k * 0.08)) % 1700) - 180} y={40 + k * 18} s={0.8} op={0.85} />)}</g>,
  Mundo: (p) => {
    const { f, t, m, e } = p, l = lista(p), n = l.length, i = daLista(p), ac = acao(p), pr = ac && ehPrece(e), luta = ac && !pr, voa = fase(t, T.solta, T.bate), cor = e ? corDaApp(e.app) : "#b45309";
    return (
      <g>
        <path d={`M-500,${CHAO - 20} Q500,${CHAO - 32} 1700,${CHAO - 18} V500 H-500 Z`} fill="#9cc069" {...L} />
        {/* a entrada da esteira SDLC, para onde vão os pedidos de conserto */}
        <g transform={`translate(${CARTEIRO} ${CHAO - 8})`} {...L}><path d="M-64,0 V-96 Q0,-136 64,-96 V0 Z" fill="#94a3b8" /><path d="M-42,0 V-62 Q0,-92 42,-62 V0 Z" fill="#0f172a" /><rect x={-92} y={-14} width={184} height={18} rx={9} fill="#334155" />{[0, 1, 2, 3].map((k) => <path key={k} d={`M${-80 + ((k * 44 + f) % 160)},-11 l6,6 l-6,6`} stroke="#cbd5e1" strokeWidth={2.6} fill="none" />)}<Rotulo x={0} y={-112} texto="esteira SDLC" tam={13} /></g>
        {l.map((s, k) => {
          const x = xs(k, n), eu = ac && k === i, bem = s.status === "ok", b = p.m.varre > 0 ? Math.max(0, 1 - Math.abs(x - entre(120, 1000, p.m.varre)) / 90) : 0, tr = HEROIS[s.app] ?? trajeDo(s.app), at = eu ? atuar(t, f, e, false) : { mao: { x: 76, y: -128 }, maoE: { x: -62, y: -92 }, testa: bem ? 0 : 0.5, boca: 0, inclina: 0, olhar: Math.sin(f / 46 + k), feliz: bem && b > 0.3 };
          return (
            <g key={s.app}>
              <Templo x={x + 24} y={CHAO - 18} s={1.3 + b * 0.06} cor={corDaApp(s.app)} aceso={bem} f={f} />
              {!bem ? [0, 1].map((j) => <circle key={j} cx={x + 14 + j * 22 + Math.sin(f / 14 + j) * 6} cy={150 - ((f * 0.6 + j * 30) % 46)} r={9 + ((f * 0.6 + j * 30) % 46) * 0.2} fill="#475569" opacity={0.5 * (1 - ((f * 0.6 + j * 30) % 46) / 46)} />) : null}
              <g transform={`translate(${x - 44} ${CHAO + 4}) scale(0.62)`}><Heroi f={f + k * 29} tr={tr} a={at} naMao={pr && eu ? (t < T.solta ? <Papiro texto={curto(e!.alvo, 9)} cor={cor} s={1.2} /> : null) : luta && eu && t >= T.solta && t < T.selo + 10 ? null : <Lanca />} /></g>
              <g transform={`translate(${x + 6} 108)`}><rect x={-86} y={-25} width={172} height={47} rx={7} fill={bem ? "#15803d" : "#b91c1c"} {...L} strokeWidth={3} /><text y={-6} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={15} fill="#fff">{s.app}</text><text y={12} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={12} fill="#fff">{`${s.nome}: ${bem ? "tudo certo" : s.erros === 1 ? "1 problema" : `${s.erros} problemas`}`}</text></g>
            </g>
          );
        })}
        {luta && n ? <Ciclope p={p} x={xs(i, n) + 52} de={xs(i, n) + 420} tam={0.66} nome={PROBLEMA[e!.alvo] ?? curto(e!.alvo.replace(/_/g, " "), 16)} /> : null}
        {luta && voa > 0 && m.b < 26 ? <g transform={`translate(${entre(xs(i, n) + 4, xs(i, n) + 44, voa)} ${214 - Math.sin(Math.PI * voa) * 18}) rotate(${88 + (m.b > 0 ? m.b * 5 : 0)}) scale(0.6)`} opacity={1 - fase(m.b, 12, 26)}><Lanca /></g> : null}
        {pr && voa > 0 && m.sai < 1 ? (() => { const a: Pt = { x: xs(i, n) + 40, y: 180 }, q = suave(voa), dentro = suave(fase(m.b, 30, 80)), queima = e!.desfecho === "falhou" && m.b > 20; return <g opacity={1 - m.sai} transform={`translate(${entre(a.x, CARTEIRO - 60, q) + dentro * 60} ${entre(a.y, CHAO - 44, q) - Math.sin(Math.PI * q) * 90})`}><Papiro s={1} giro={voa < 1 ? Math.sin(f / 4) * 12 : 0} texto={curto(e!.alvo, 9)} cor={cor} />{queima ? <g transform="translate(0 18)"><Chamas f={f} s={0.8} /></g> : null}{e!.desfecho === "resolvido" && m.b > 20 ? <text x={0} y={-30} textAnchor="middle" fontSize={34} fill="#22c55e" stroke={LINHA} strokeWidth={5} paintOrder="stroke">✓</text> : null}</g>; })() : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Olimpo: Zeus vê quem acabou de agir
const posO = (k: number) => ({ x: 424 + (k % 7) * 128 + (k < 7 ? 0 : 64), y: k < 7 ? 92 : 222 });
const quemO = (p: Props) => guardioes(p).findIndex((g) => g.id === p.e?.agente);
const olimpo: Oficio = {
  placa: "vê tudo o que os guardiões fazem", ocioso: "Zeus está no Olimpo. Esperando notícias dos guardiões.", zoom: 1.6, seloEm: { x: 0, y: 78 },
  heroi: trajeDo("olimpo"), mao: Raio, voa: Raio,
  alvo: (p) => { const k = quemO(p); return k < 0 ? { x: 800, y: 170 } : posO(k); },
  Fundo: ({ f }) => <g><Ceu id="oli-c" f={f} cores={["#3b6fb8", "#a9d3f2", "#ffe9c2"]} />{[0, 1, 2].map((k) => <g key={k} opacity={0.4}><Coluna x={560 + k * 280} y={400} h={360} w={50} /></g>)}</g>,
  Mundo: (p) => {
    const { f, m, e } = p, l = guardioes(p), i = quemO(p), ev = acao(p);
    return (
      <g>
        {[0, 1, 2, 3, 4, 5, 6, 7].map((k) => <Nuvem key={k} x={300 + k * 150 + Math.sin(f / 40 + k) * 12} y={326 + (k % 2) * 10} s={1.6} />)}
        {l.slice(0, 14).map((g, k) => { const q = posO(k), eu = ev && k === i, s = eu ? 1 + m.ve * 0.14 * (1 - m.sai) : 1, b = p.m.varre > 0 ? Math.max(0, 1 - Math.abs(k / l.length - p.m.varre) * 8) : 0; return (
          <g key={g.id} transform={`translate(${q.x} ${q.y + Math.sin(f / 25 + k) * 4}) scale(${s})`}>
            {eu && m.b >= 0 ? <circle r={58 + Math.sin(f / 4) * 3} fill="#fde047" opacity={0.5 * (1 - m.sai)} /> : null}
            <Rosto id={g.id} f={f + k * 23} clip={`oli-${g.id}`} h={{ olhar: i >= 0 && ev && !eu ? Math.max(-1, Math.min(1, (posO(i).x - q.x) / 160)) : Math.sin(f / 50 + k), testa: eu && m.b < 0 ? m.ve : 0, boca: eu && m.b >= 0 && m.b < 60 ? 0.3 + 0.4 * Math.abs(Math.sin(f / 3)) : 0, feliz: (eu && m.ok && m.b > 20) || b > 0.5, dorme: g.pausado }} />
            <g transform="translate(0 64)" {...L} strokeWidth={2.6}><path d="M-56,4 q-6,-18 16,-18 q8,-14 26,-8 q18,-12 30,4 q24,-4 26,14 q4,14 -18,14 H-38 q-18,0 -18,-6 Z" fill="#fff" /></g><Nome g={g} y={66} />
            {eu && m.mal > 0.3 && m.b < 0 ? <Interroga p={{ x: 46, y: -34 }} f={f} /> : null}
          </g>); })}
      </g>
    );
  },
};

export const GERAIS = { panteao, semideuses, olimpo };
export const nomeDoEvento = (gs: Guardiao[]) => (e: Evento) => gs.find((g) => g.id === e.agente)?.nome ?? (e.agente === "semideus" ? "Semideuses" : e.agente || "Panteão");
