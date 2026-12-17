import React from "react";
import { LINHA, SANS } from "../Palco";
import { entre, estala, fase, freia, suave, type Pt } from "../cinema";
import { corNota, meta } from "../dados";
import { T, type Oficio, type Props } from "./CenaOficio";
import { arr, num, obj, str } from "./logs";
import { apps6, CHAO, daApp, ilumina, lado } from "./oficiosA";
import { Ceu, Chamas, Coluna, corDaApp, curto, Interroga, L, Nuvem, OURO, Papiro, Rotulo, semente } from "./pecas";

const evento = (p: Props) => p.e !== null && p.e.desfecho !== "ronda";

// ---------------------------------------------------------------- Argos: cem olhos sobre os faróis das apps
const Olho: React.FC<{ f: number }> = ({ f }) => <g {...L}><ellipse rx={26} ry={17} fill="#fff" /><circle r={11} fill="#10b981" strokeWidth={2.6} /><circle r={5} fill={LINHA} stroke="none" /><circle cx={-4} cy={-5} r={3} fill="#fff" stroke="none" /><path d={`M-26,0 Q0,${-26 - Math.sin(f / 4) * 3} 26,0`} fill="none" strokeWidth={4} /></g>;
const argos: Oficio = {
  placa: "vigia de cem olhos", ocioso: "Os cem olhos estão abertos. Esperando o pulso das apps.", feixe: "#6ee7b7",
  heroi: { manto: "#047857", cabelo: "#1d1d2b", cemOlhos: true, cabeca: "diadema", tunica: "#d1fae5" }, mao: ({ f }) => <g transform="translate(0 -24)"><Olho f={f} /></g>, voa: ({ f }) => <Olho f={f} />,
  alvo: (p) => ({ x: lado(daApp(p), apps6(p).length, 380, 1180), y: 150 }),
  Fundo: ({ f }) => <g><Ceu id="arg-c" f={f} cores={["#050b1f", "#0f2f4f", "#2f6f7f"]} estrelas={46} /><circle cx={720} cy={60} r={30} fill="#fef3c7" /></g>,
  Mundo: (p) => {
    const { f, m, e, bruto } = p, l = apps6(p), x = (k: number) => lado(k, l.length, 380, 1180), i = daApp(p), par = obj(obj(bruto).saude).apps_paradas, paradas = Array.isArray(par) ? par.map(String) : [], procs = p.g ? meta(p.g, "procs_saudaveis") : null;
    return (
      <g>
        <rect x={-200} y={232} width={1900} height={300} fill="#0c3a52" />{Array.from({ length: 30 }, (_, k) => <path key={k} d={`M${((k * 97 + f * 0.5) % 1500) - 60},${246 + (k % 6) * 15} q12,-7 24,0 q12,7 24,0`} stroke="#2f7f99" strokeWidth={3} fill="none" opacity={0.8} />)}
        {l.map((a, k) => {
          const eu = evento(p) && k === i, apagado = eu ? m.mal > 0.4 || (m.b < 0 && m.ve > 0.5) : a !== "" && paradas.includes(a), luz = apagado ? 0 : eu && m.b > 0 ? 1.25 : 1, b = ilumina(p, x(k)), gx = Math.sin(f / 26 + k * 1.3) * 60;
          return (
            <g key={k}>
              {luz > 0 ? <polygon points={`${x(k)},128 ${x(k) + gx - 46},${-30} ${x(k) + gx + 46},${-30}`} fill="#fef08a" opacity={0.2 * luz} /> : null}
              <path d={`M${x(k) - 62},${CHAO + 8} Q${x(k) - 40},${CHAO - 34} ${x(k)},${CHAO - 32} Q${x(k) + 44},${CHAO - 36} ${x(k) + 62},${CHAO + 8} Z`} fill="#5a5344" {...L} />
              <g {...L}><polygon points={`${x(k) - 23},${CHAO - 30} ${x(k) - 15},150 ${x(k) + 15},150 ${x(k) + 23},${CHAO - 30}`} fill="#f5ead4" />{[176, 214, 250].map((y, j) => <polygon key={y} points={`${x(k) - 17 - j * 2},${y} ${x(k) + 17 + j * 2},${y} ${x(k) + 19 + j * 2},${y + 15} ${x(k) - 19 - j * 2},${y + 15}`} fill={a ? corDaApp(a) : "#94a3b8"} strokeWidth={2.4} />)}<rect x={x(k) - 23} y={142} width={46} height={10} fill="#78716c" /><rect x={x(k) - 14} y={114} width={28} height={28} fill={apagado ? "#1f2937" : "#fef08a"} /><path d={`M${x(k) - 21},115 L${x(k)},92 L${x(k) + 21},115 Z`} fill="#b45309" /></g>
              {luz > 0 ? <circle cx={x(k)} cy={128} r={26 + Math.sin(f / 7 + k) * 4} fill="#fef08a" opacity={0.35 * luz} /> : <path d={`M${x(k)},90 q10,-12 0,-24 q-10,-12 2,-24`} stroke="#94a3b8" strokeWidth={5} fill="none" opacity={0.7} />}
              {b > 0.3 ? <g transform={`translate(${x(k)} 70) scale(${b})`}><Olho f={f} /></g> : null}
              {apagado ? <Interroga p={{ x: x(k) + 36, y: 120 }} f={f} /> : null}
              <Rotulo x={x(k)} y={CHAO + 2} texto={a || "app"} tam={12} />
            </g>
          );
        })}
        {procs !== null ? <Rotulo x={1180} y={40} texto={`processos de pé: ${Math.round(procs)}%`} tam={12} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Mnemósine: a biblioteca (OpenMetadata)
const mnemosine: Oficio = {
  placa: "memória do catálogo", ocioso: "A biblioteca está em silêncio. Esperando a próxima leitura do catálogo.",
  heroi: { manto: "#6d28d9", cabelo: "#2a1646", estilo: "longo", cabeca: "estrelas", tunica: "#ede9fe" },
  mao: ({ f }) => <g transform={`rotate(${Math.sin(f / 14) * 5})`}><Papiro s={0.85} cor="#6d28d9" /></g>, voa: ({ f }) => <g transform={`rotate(${f * 18})`}><polygon points="0,-30 8,-9 30,-8 13,6 19,28 0,15 -19,28 -13,6 -30,-8 -8,-9" fill={OURO} {...L} /></g>,
  alvo: (p) => (/openmetadata/.test(p.e?.tipo ?? "") ? { x: 790, y: 170 } : { x: lado(daApp(p), apps6(p).length, 420, 1160), y: 190 }),
  Fundo: ({ f }) => <g><rect x={-300} y={-200} width={1900} height={800} fill="#2e1a5e" />{Array.from({ length: 12 }, (_, k) => <rect key={k} x={-80 + k * 130} y={-40} width={10} height={460} fill="#3f2780" />)}<circle cx={800} cy={120} r={280 + Math.sin(f / 22) * 8} fill="#a78bfa" opacity={0.15} /></g>,
  Mundo: (p) => {
    const { f, m, e, g } = p, l = apps6(p), om = /openmetadata/.test(e?.tipo ?? ""), i = daApp(p), x = (k: number) => lado(k, l.length, 420, 1160), no = g ? meta(g, "om_online") : null, escuro = om ? m.mal : 0, cob = g ? meta(g, "cobertura_catalogo") : null, fk = g ? meta(g, "integridade_fks") : null;
    return (
      <g>
        <rect x={-100} y={CHAO - 4} width={1600} height={200} fill="#8b5a2b" {...L} />{Array.from({ length: 13 }, (_, k) => <line key={k} x1={k * 120} y1={CHAO} x2={k * 120 - 30} y2={CHAO + 60} stroke="#6b421c" strokeWidth={3} />)}
        <g {...L}><rect x={340} y={44} width={900} height={CHAO - 42} fill="#6b421c" />{[0, 1, 2].map((j) => <rect key={j} x={356} y={58 + j * 80} width={868} height={68} fill="#33200e" />)}</g>
        {l.map((a, k) => { const eu = evento(p) && !om && k === i, b = ilumina(p, x(k)); return (
          <g key={k}>{[0, 1, 2].map((j) => Array.from({ length: 4 }, (_, q) => { const cai = om ? escuro : eu ? m.mal : 0, d = semente(k * 13 + j * 4 + q); return <g key={`${j}${q}`} transform={`translate(${x(k) - 48 + q * 29 + cai * (d - 0.5) * 90} ${92 + j * 80 + (q % 2) * 10 + cai * cai * (j === 2 ? 34 : 190 - j * 80) * (0.5 + d * 0.5)}) rotate(${cai * (d - 0.5) * 260})`} {...L} strokeWidth={2.4}><rect x={-13} y={-11} width={26} height={44} rx={6} fill={q % 2 ? "#f4e2b4" : "#e3c988"} /><rect x={-13} y={4} width={26} height={9} fill={a ? corDaApp(a) : "#94a3b8"} strokeWidth={1.8} /></g>; }))}
            <Rotulo x={x(k)} y={CHAO - 6} texto={a || "app"} tam={12} />{b > 0.3 ? <g transform={`translate(${x(k)} 170) scale(${b})`}><circle r={60} fill="#fde68a" opacity={0.25} /><text y={14} textAnchor="middle" fontSize={44} fill="#4ade80" stroke={LINHA} strokeWidth={5} paintOrder="stroke">✓</text></g> : null}</g>); })}
        {/* a lâmpada do catálogo: acesa = OpenMetadata no ar */}
        <g transform="translate(790 36)" {...L}><path d="M0,-120 V-8" stroke={OURO} strokeWidth={4} /><path d="M-40,0 Q0,34 40,0 Z" fill="#b8863b" />{no !== 0 && escuro < 0.5 ? <g transform="translate(0 2)"><circle cy={-18} r={50 + Math.sin(f / 6) * 4} fill="#fde68a" opacity={0.3} stroke="none" /><Chamas f={f} s={0.7} /></g> : <path d="M0,0 q10,-12 0,-24 q-10,-10 2,-20" stroke="#cbd5e1" strokeWidth={4} fill="none" />}</g>
        {escuro > 0 ? <rect x={-200} y={-200} width={1900} height={800} fill="#05020f" opacity={0.5 * escuro} /> : null}{escuro > 0.4 ? <Interroga p={{ x: 850, y: 120 }} f={f} /> : null}
        {cob !== null ? <Rotulo x={1120} y={26} texto={`apps no catálogo: ${Math.round(cob)}%${fk === null ? "" : `, ligações: ${Math.round(fk)}%`}`} tam={12} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Odisseu: a flecha que atravessa os machados (o portão dos cards)
const ANEIS: [string, RegExp][] = [["Spec", /'?Spec/i], ["Arquivos", /Arquivos/i], ["Aceite", /Aceite/i], ["Descrição", /descri[çc][ãa]o vaga|curta demais/i]];
const XM = [560, 720, 880, 1040];
/** Quantos machados a flecha atravessa: para no primeiro campo que o log diz que falta. */
const ateOnde = (p: Props) => { const pr = str(p.e?.extra.problemas), i = pr ? ANEIS.findIndex(([, re]) => re.test(pr)) : -1; return i < 0 ? (p.e?.desfecho === "falhou" ? 0 : 4) : i; };
const odisseu: Oficio = {
  placa: "portão dos cards", ocioso: "O mar está calmo. Esperando o próximo card do Jira.", zoom: 1.25, seloEm: { x: 0, y: 34 },
  heroi: { manto: "#0369a1", cabelo: "#5a3210", barba: true, cabeca: "louro", tunica: "#e0f2fe" },
  mao: () => <g {...L} transform="rotate(8)"><path d="M-8,-74 Q46,0 -8,74" fill="none" stroke={LINHA} strokeWidth={13} strokeLinecap="round" /><path d="M-8,-74 Q46,0 -8,74" fill="none" stroke="#b8863b" strokeWidth={7} strokeLinecap="round" /><path d="M-8,-74 L-14,0 L-8,74" fill="none" stroke="#fff" strokeWidth={2} /></g>,
  voa: () => <g {...L} strokeWidth={2.6}><line x1={-50} y1={0} x2={30} y2={0} stroke={LINHA} strokeWidth={7} /><line x1={-50} y1={0} x2={30} y2={0} stroke="#b8863b" strokeWidth={3} /><polygon points="46,0 24,-10 24,10" fill="#e2e8f0" /><path d="M-50,0 l-12,-10 h14 l10,10 l-10,10 h-14 Z" fill="#ef4444" /></g>,
  alvo: (p) => ({ x: evento(p) && p.e!.tipo === "card" ? (ateOnde(p) >= 4 ? 1160 : XM[ateOnde(p)] - 26) : 800, y: 190 }),
  Fundo: ({ f }) => <g><Ceu id="odi-c" f={f} cores={["#1f6fae", "#8fd3ee", "#fff0c9"]} /><circle cx={760} cy={96} r={38} fill="#fff7c2" /><Nuvem x={((f * 0.4) % 1600) - 150} y={60} s={1.1} op={0.8} /><Nuvem x={((f * 0.25 + 700) % 1600) - 150} y={104} s={0.8} op={0.7} /></g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, card = evento(p) && e!.tipo === "card", passou = ateOnde(p), antes = num(e?.extra.nota_antes), depois = num(e?.extra.nota_depois), pron = g ? meta(g, "prontidao_cards") : null, K = 1180, atira = evento(p) && m.b >= 0;
    return (
      <g>
        <rect x={-200} y={222} width={1900} height={120} fill="#1d7fa8" />{Array.from({ length: 26 }, (_, k) => <path key={k} d={`M${((k * 113 + f * 0.9) % 1600) - 80},${232 + (k % 3) * 14} q14,-9 28,0 q14,9 28,0`} stroke="#bfe9f5" strokeWidth={3} fill="none" />)}
        {/* convés do navio e mastro */}
        <g transform={`rotate(${Math.sin(f / 40) * 0.5} 770 300)`}>
          <rect x={250} y={264} width={1120} height={120} fill="#9a6232" {...L} />{[0, 1, 2].map((k) => <line key={k} x1={250} x2={1370} y1={284 + k * 22} y2={284 + k * 22} stroke="#74451f" strokeWidth={3} />)}<rect x={250} y={256} width={1120} height={12} fill="#c98a4c" {...L} />
          <g {...L}><rect x={430} y={-120} width={16} height={380} fill="#74451f" /><path d={`M446,-60 Q${556 + Math.sin(f / 24) * 16},10 446,120 Z`} fill="#f8fafc" /><path d={`M446,8 Q${534 + Math.sin(f / 24) * 14},22 446,56 Z`} fill="#0ea5e9" strokeWidth={2.4} /></g>
          {/* os machados: cada anel é um campo que o card precisa ter */}
          {ANEIS.map(([nome, re], k) => { const falta = card && re.test(str(e!.extra.problemas)), vista = card && t > T.chega + 14 + k * 8; return (
            <g key={nome} transform={`translate(${XM[k]} 0) rotate(${atira && card && k === passou ? Math.sin(m.b / 2) * 5 * Math.exp(-m.b / 20) : 0} 0 258)`} {...L}>
              <rect x={-6} y={150} width={12} height={108} fill="#74451f" /><path d="M-6,150 Q-58,132 -52,196 Q-40,184 -6,204 Z" fill="#cbd5e1" /><path d="M6,150 Q58,132 52,196 Q40,184 6,204 Z" fill="#94a3b8" />
              <circle cy={146} r={20} fill="none" stroke={LINHA} strokeWidth={13} transform="translate(0 44)" /><circle cy={190} r={20} fill={vista && falta ? "#7f1d1d" : "none"} stroke={vista ? (falta ? "#ef4444" : "#22c55e") : OURO} strokeWidth={7} />{vista && falta ? <path d="M-9,181 L9,199 M9,181 L-9,199" stroke="#fecaca" strokeWidth={5} strokeLinecap="round" /> : null}
              <Rotulo x={0} y={238} texto={nome} tam={12} cor={vista ? (falta ? "#b91c1c" : "#15803d") : LINHA} /></g>); })}
          {/* o card, pendurado na frente dos machados */}
          <g transform={`translate(${K} ${190 + Math.sin(f / 18) * 3})`}><circle r={44} fill="#fff" {...L} /><circle r={30} fill="#ef4444" {...L} strokeWidth={2.6} /><circle r={15} fill="#fff" {...L} strokeWidth={2.4} /></g>
          {evento(p) && m.ve > 0 ? <g opacity={m.ve * (1 - m.sai)}><Papiro x={K} y={entre(20, 116, m.ve)} s={1.5} texto={curto(e!.alvo || "card", 9)} cor="#0369a1" /></g> : null}
          {atira && m.sai < 1 ? <g opacity={1 - m.sai} transform={`translate(${card ? (passou >= 4 ? K - 30 : XM[passou] - 50) : 790} 190) rotate(${Math.sin(m.b) * 5 * Math.exp(-m.b / 10)})`} {...L} strokeWidth={2.6}><line x1={-70} y1={0} x2={30} y2={0} strokeWidth={7} /><line x1={-70} y1={0} x2={30} y2={0} stroke="#b8863b" strokeWidth={3} /><path d="M-70,0 l-12,-10 h14 l10,10 l-10,10 h-14 Z" fill="#ef4444" /></g> : null}
          {card && antes !== null && m.ve > 0.5 ? <g transform="translate(800 92)" opacity={1 - m.sai}><rect x={-150} y={-24} width={300} height={44} rx={8} fill="#fffaf0" {...L} strokeWidth={3} /><text x={-138} y={-5} fontFamily={SANS} fontWeight={800} fontSize={13} fill={LINHA}>{`nota do card: ${Math.round(m.b >= 0 && depois !== null ? depois : antes)}`}</text><rect x={-138} y={2} width={276} height={11} rx={5} fill="#e2e8f0" /><rect x={-138} y={2} width={2.76 * entre(antes, depois ?? antes, m.pos)} height={11} rx={5} fill={corNota(depois ?? antes)} /><path d={`M${-138 + 2.76 * 80},-1 V17`} stroke={LINHA} strokeWidth={3} /></g> : null}
        </g>
        {pron !== null ? <Rotulo x={1150} y={40} texto={`cards prontos: ${Math.round(pron)}%`} tam={12} /> : null}
        {p.m.varre > 0 ? <g transform={`translate(${entre(480, 1120, p.m.varre)} ${110 + Math.sin(f / 9) * 6})`}><path d="M-26,0 Q-12,-16 0,0 Q12,-16 26,0" stroke={LINHA} strokeWidth={5} fill="none" strokeLinecap="round" /></g> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Arquimedes: o templo dos pilares e o guindaste
export type Pilar = { nome: string; icone: string; score: number };
const pilares = (p: Props) => (obj(p.bruto).pilares as Pilar[] | undefined) ?? [];
const pilarDoEvento = (p: Props, l: Pilar[]) => { const s = p.e?.fato ?? "", i = l.findIndex((q) => q.nome && s.includes(q.nome.slice(0, 14))); return i < 0 ? 3 : i; };
const Engrenagem: React.FC<{ f: number; s?: number }> = ({ f, s = 1 }) => <g transform={`rotate(${f * 7}) scale(${s})`} {...L}>{Array.from({ length: 8 }, (_, k) => <rect key={k} x={-6} y={-30} width={12} height={13} fill="#b8863b" transform={`rotate(${k * 45})`} />)}<circle r={21} fill={OURO} /><circle r={8} fill="#0c4a6e" /></g>;
const arquimedes: Oficio = {
  placa: "engenheiro do templo", ocioso: "O canteiro está armado. Esperando a medição dos pilares.",
  heroi: { manto: "#0284c7", cabelo: "#cbd5e1", barba: true, cabeca: "diadema", tunica: "#f0f9ff" }, mao: ({ f }) => <g transform="translate(0 -16)"><Engrenagem f={f} s={0.9} /></g>, voa: ({ f }) => <Engrenagem f={f * 3} />,
  alvo: (p) => { const l = pilares(p); return { x: lado(pilarDoEvento(p, l), Math.max(8, l.length), 400, 1180), y: 206 }; },
  Fundo: ({ f }) => <g><Ceu id="arq-c" f={f} cores={["#3a8fc9", "#b5e3f5", "#fdf0d0"]} /><path d="M-60,330 Q260,200 520,268 T1000,220 T1400,280 V420 H-60 Z" fill="#8fb28a" /><Nuvem x={((f * 0.3) % 1600) - 150} y={50} s={1} op={0.85} /></g>,
  Mundo: (p) => {
    const { f, t, m, e } = p, real = pilares(p), l = real.length ? real : Array.from({ length: 8 }, () => ({ nome: "", icone: "", score: 100 })), x = (k: number) => lado(k, l.length, 400, 1180), i = evento(p) ? pilarDoEvento(p, l) : -1, H = 138, xg = i >= 0 ? x(i) : 1230, vem = suave(fase(t, T.chega, T.age)), desce = fase(m.b, -14, 0);
    return (
      <g>
        <rect x={-100} y={CHAO - 2} width={1600} height={200} fill="#d8c08e" {...L} />
        <g {...L}><rect x={344} y={CHAO - 14} width={892} height={18} fill="#efe6d6" /><rect x={356} y={CHAO - 28} width={868} height={16} fill="#f7f0e2" /></g>
        {l.map((q, k) => { const eu = k === i, b = ilumina(p, x(k)), h = H * (0.35 + 0.65 * Math.min(1, q.score / 100)), cai = eu ? m.mal : 0; return (
          <g key={k}><g transform={`rotate(${Math.sin(f / 2.4) * cai * 2} ${x(k)} ${CHAO - 28})`}><Coluna x={x(k)} y={CHAO - 28} h={eu && m.ok ? entre(h, H, m.pos * (1 - m.sai)) : h} w={38} cor={eu && cai > 0.3 ? "#f3c9b4" : "#efe6d6"} />{q.score < 80 || eu ? <path d={`M${x(k) - 8},${CHAO - 60} l8,-16 l-8,-12 l10,-18`} stroke={LINHA} strokeWidth={3.5} fill="none" opacity={eu && m.ok ? 1 - m.pos : 0.8} /> : null}</g>
            {real.length ? <g><Rotulo x={x(k)} y={CHAO - 8} texto={`${Math.round(q.score)}%`} tam={13} claro cor={q.score >= 80 ? "#15803d" : q.score >= 50 ? "#b45309" : "#b91c1c"} /><text x={x(k)} y={CHAO - 62} textAnchor="middle" fontSize={20}>{q.icone}</text></g> : null}{b > 0.3 ? <circle cx={x(k)} cy={200} r={46 * b} fill="none" stroke="#0284c7" strokeWidth={5} opacity={b} /> : null}</g>); })}
        {/* frontão */}
        <g {...L} transform={`translate(0 ${-Math.abs(Math.sin(f / 2)) * (i >= 0 ? m.mal * 2 : 0)})`}><rect x={350} y={110} width={880} height={18} fill="#efe6d6" /><polygon points="342,110 790,28 1238,110" fill="#f7f0e2" /><polygon points="450,100 790,44 1130,100" fill="#0369a1" /><text x={790} y={90} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={900} fontSize={24} fill={OURO} stroke="none">EUREKA</text></g>
        {/* guindaste com o tambor novo */}
        {i >= 0 && m.sai < 1 ? <g opacity={1 - m.sai}><g {...L}><path d={`M1262,${CHAO} L${1262},-40`} stroke="#74451f" strokeWidth={15} /><path d={`M1262,-30 H${entre(1262, xg, vem) - 16}`} stroke="#74451f" strokeWidth={13} /></g><g transform="translate(1262 -30)"><Engrenagem f={f} s={0.8} /></g><path d={`M${entre(1262, xg, vem)},-26 V${entre(40, 150, desce)}`} stroke={LINHA} strokeWidth={4} opacity={m.b > 8 ? 0 : 1} />{m.b < 8 || !m.ok ? <g transform={`translate(${entre(1262, xg, vem)} ${entre(58, 170, desce) - (m.ok ? 0 : freia(fase(m.b, 4, 40)) * 120)}) rotate(${m.b < 0 ? Math.sin(t / 12) * 5 : 0})`} {...L}><rect x={-24} y={-18} width={48} height={38} fill="#fff8ea" />{[-12, 0, 12].map((q) => <line key={q} x1={q} x2={q} y1={-14} y2={16} stroke="#c8b99a" strokeWidth={3} />)}</g> : null}</g> : null}
        {i >= 0 && m.mal > 0.2 ? <Interroga p={{ x: x(i) + 34, y: 150 }} f={f} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Deméter: a fazenda dos bancos (silos, ovelhas órfãs e trigo)
const Ovelha: React.FC<{ x: number; y: number; f: number; s?: number; vira?: boolean; preta?: boolean }> = ({ x, y, f, s = 1, vira, preta }) => <g transform={`translate(${x} ${y - Math.abs(Math.sin(f / 5)) * 4}) scale(${vira ? -s : s} ${s})`} {...L} strokeWidth={2.6}>{[-10, -3, 8, 14].map((q, k) => <line key={q} x1={q} y1={-8} x2={q + Math.sin(f / 4 + k) * 4} y2={2} strokeWidth={5} />)}<path d="M-20,-14 q-6,-12 6,-14 q4,-10 14,-5 q10,-6 15,4 q10,4 4,14 q-2,10 -14,7 q-10,6 -15,0 q-9,2 -10,-6 Z" fill={preta ? "#cbd5e1" : "#fff"} /><ellipse cx={22} cy={-20} rx={8} ry={10} fill="#3f3a36" /><circle cx={24} cy={-22} r={2} fill="#fff" stroke="none" /></g>;
const ehOrfao = (p: Props) => /orfao/.test(p.e?.tipo ?? ""), ehSilo = (p: Props) => /pk|backup|diagrama/.test(p.e?.tipo ?? "");
const demeter: Oficio = {
  placa: "fazenda dos bancos", ocioso: "O campo está pronto. Esperando a ronda dos bancos.",
  heroi: { manto: "#15803d", cabelo: "#a16207", estilo: "longo", cabeca: "espigas", tunica: "#fef9c3" },
  mao: () => <g {...L}><path d="M-2,26 L2,-16" stroke={LINHA} strokeWidth={11} strokeLinecap="round" /><path d="M-2,26 L2,-16" stroke="#8a5a2b" strokeWidth={6} strokeLinecap="round" /><path d="M2,-16 C-6,-64 40,-84 66,-50 C40,-64 18,-50 12,-18 Z" fill="#dbe4ee" /></g>,
  voa: ({ f }) => <g transform={`rotate(${-f * 22})`} {...L}><path d="M-6,20 L-2,-6" strokeWidth={10} /><path d="M-4,-4 C-12,-50 34,-70 58,-38 C34,-50 14,-38 8,-6 Z" fill="#dbe4ee" /></g>, volta: true,
  alvo: (p) => (ehOrfao(p) ? { x: 640, y: 262 } : ehSilo(p) ? { x: 960, y: 200 } : { x: 700, y: 250 }),
  Fundo: ({ f }) => <g><Ceu id="dem-c" f={f} cores={["#4aa3d8", "#c9ecf5", "#fff2c4"]} /><circle cx={560} cy={70} r={36} fill="#fff3a0" /><path d="M-60,330 Q200,150 520,240 T1000,190 T1400,250 V420 H-60 Z" fill="#8dbb5a" /><Nuvem x={((f * 0.35) % 1600) - 150} y={56} s={0.9} op={0.9} /></g>,
  Mundo: (p) => {
    const { f, m, e, g } = p, orf = g ? meta(g, "colunas_sem_fk") : null, det = g?.slos.find((s) => s.id === "colunas_sem_fk")?.detalhe ?? "", soltas = /(\d+)\s*órf/.exec(det)?.[1], semPk = g ? meta(g, "tabelas_sem_pk") : null, saude = g?.slos.find((s) => s.id === "bancos_saude_pct")?.detalhe ?? "", nb = Number(/(\d+)\s*bancos/.exec(saude)?.[1] ?? 6), audit = evento(p) && !ehOrfao(p) && !ehSilo(p);
    return (
      <g>
        <path d={`M-100,${CHAO - 34} Q500,${CHAO - 54} 1500,${CHAO - 30} V500 H-100 Z`} fill="#a9c95a" {...L} />
        {/* silos: um por banco */}
        {Array.from({ length: Math.min(7, nb) }, (_, k) => { const x = 870 + k * 62, eu = evento(p) && ehSilo(p) && k === 1, b = ilumina(p, x); return <g key={k} transform={`translate(${x} ${CHAO - 40 + (k % 2) * 10}) rotate(${eu ? Math.sin(f / 2.4) * m.mal * 3 : 0})`} {...L}><rect x={-24} y={-92} width={48} height={92} fill={k % 2 ? "#e2a86b" : "#d4915a"} /><path d="M-29,-92 Q0,-134 29,-92 Z" fill={eu && m.mal > 0.3 ? "#b91c1c" : "#7c2d12"} transform={`translate(0 ${eu ? -m.mal * 26 : 0}) rotate(${eu ? m.mal * 18 : 0})`} />{[-70, -46, -22].map((y) => <line key={y} x1={-24} x2={24} y1={y} y2={y} stroke="#7c4a1e" strokeWidth={3} />)}<rect x={-9} y={-30} width={18} height={30} fill="#5b3417" strokeWidth={2.6} />{b > 0.3 ? <circle cy={-60} r={34 * b} fill="none" stroke="#fff" strokeWidth={4} /> : null}</g>; })}
        <Rotulo x={1060} y={CHAO - 2} texto={saude ? curto(saude.replace(" · ", ", "), 30) : "bancos"} tam={12} />
        {evento(p) && ehSilo(p) && m.mal > 0.2 ? <Interroga p={{ x: 966, y: 126 }} f={f} /> : null}
        {/* trigo, que a foice corta numa auditoria */}
        {Array.from({ length: 30 }, (_, k) => { const x = 340 + k * 16, c = audit && m.b > 0 ? fase(m.b, k * 0.6, 8 + k * 0.6) * (1 - m.sai) : 0, v = Math.sin(f / 14 + k * 0.5) * 5 + ilumina(p, x) * 12; return <g key={k} transform={`translate(${x} ${CHAO - 26 + (k % 3) * 9}) rotate(${v + c * 86})`}><line x1={0} y1={0} x2={0} y2={-46} stroke="#a16207" strokeWidth={3} />{[0, 1, 2, 3].map((j) => <ellipse key={j} cx={j % 2 ? 4 : -4} cy={-38 - j * 6} rx={4} ry={6.5} fill="#eab308" stroke={LINHA} strokeWidth={1.4} />)}</g>; })}
        {/* ovelhas órfãs: linhas sem dono; no evento elas debandam, e só voltam ao cercado se resolveu */}
        <g {...L} strokeWidth={3}>{[0, 1, 2, 3, 4].map((k) => <rect key={k} x={560 + k * 44} y={CHAO - 22} width={9} height={34} fill="#8a5a2b" />)}<path d={`M556,${CHAO - 12} H750 M556,${CHAO + 2} H750`} stroke="#8a5a2b" strokeWidth={7} /></g>
        {Array.from({ length: orf ? 6 : 0 }, (_, k) => { const foge = ehOrfao(p) && evento(p) ? m.mal : 0, casa: Pt = { x: 590 + k * 28, y: CHAO + 2 - (k % 2) * 8 }, longe: Pt = { x: 420 + k * 108, y: CHAO + 12 - (k % 3) * 26 }, solto = Math.max(foge, 0.25), bx = entre(casa.x, longe.x, solto) + Math.sin(f / 30 + k * 2) * 18; return <Ovelha key={k} x={bx} y={entre(casa.y, longe.y, solto)} f={foge > 0.3 ? f * 2 : f + k * 9} s={1.05} vira={Math.cos(f / 30 + k * 2) < 0} preta={k % 3 === 0} />; })}
        {soltas ? <Rotulo x={520} y={CHAO - 92} texto={`${soltas} registros órfãos`} tam={13} cor="#b91c1c" /> : null}{semPk ? <Rotulo x={940} y={84} texto={`${Math.round(semPk)} tabela${semPk === 1 ? "" : "s"} sem chave`} tam={12} cor="#b91c1c" /> : null}
        
      </g>
    );
  },
};

export const OFICIOS_B: Record<string, Oficio> = { argos, mnemosine, odisseu, arquimedes, demeter };
