import React from "react";
import { Cerbero } from "../../fila/cerbero";
import { LINHA, SANS, useDesde } from "../Palco";
import { entre, fase, freia, suave } from "../cinema";
import { meta } from "../dados";
import { T, type Oficio, type Props } from "./CenaOficio";
import { Heroi, type Atuacao } from "./Heroi";
import { ESTACOES, haQuanto, num, obj, str, TRILHAS, type Ligacao, type No } from "./logs";
import { Ceu, Chamas, Coluna, curto, Interroga, L, Nuvem, OURO, Rocha, Rotulo, semente } from "./pecas";
import { Rosto, TRAJES } from "./rostos";

// Cérbero manda na fila, Atlas segura a esteira SDLC e Arquimedes constrói a arquitetura dos agentes.
const CHAO = 302;
const acao = (p: Props) => p.e !== null && p.e.desfecho !== "ronda" && p.e.desfecho !== "obra";
const lado = (k: number, n: number, a: number, b: number) => (n <= 1 ? (a + b) / 2 : a + (k * (b - a)) / (n - 1));

// ---------------------------------------------------------------- Cérbero: a porta da IA deixa entrar uma tarefa por vez
const ehArma = (p: Props) => /arma/.test(p.e?.tipo ?? ""), ehRam = (p: Props) => /ram|memoria|latencia/.test(p.e?.tipo ?? ""), ehZumbi = (p: Props) => /zumbi|travada|derrubar|reserva/.test(p.e?.tipo ?? "");
const PORTA = 432, FILA0 = 590;
const Alma: React.FC<{ x: number; y: number; f: number; cor?: string; s?: number; olho?: boolean }> = ({ x, y, f, cor = "#c7d2fe", s = 1, olho = true }) => (
  <g transform={`translate(${x} ${y + Math.sin(f / 9) * 4}) scale(${s})`} {...L} strokeWidth={3}><path d={`M-17,0 C-19,-44 19,-44 17,0 l-6,${-6 + Math.sin(f / 5) * 2} l-6,7 l-5,-7 l-5,7 l-6,-7 Z`} fill={cor} />{olho ? <g fill={LINHA} stroke="none"><circle cx={-6} cy={-20} r={3} /><circle cx={6} cy={-20} r={3} /><ellipse cy={-11} rx={3} ry={2.4} /></g> : null}</g>
);
const ArmaGrande: React.FC<{ f: number; nome: string }> = ({ f, nome }) => (
  <g {...L}>{/martelo|clava/i.test(nome) ? <g><rect x={-7} y={-30} width={14} height={100} fill="#7a4a20" /><rect x={-48} y={-76} width={96} height={52} rx={6} fill="#b8863b" /><path d="M-40,-66 H30" stroke="#fde68a" strokeWidth={6} strokeLinecap="round" /></g>
    : /fa[ií]sca|arco|adaga/i.test(nome) ? <g><circle r={34 + Math.sin(f / 4) * 4} fill="#fde047" opacity={0.35} stroke="none" /><polygon points="0,-56 13,-13 54,0 13,13 0,56 -13,13 -54,0 -13,-13" fill="#fde047" /></g>
    : <g><polygon points="-14,40 14,40 12,-66 0,-92 -12,-66" fill="#dbe4ee" /><line x1={0} y1={30} x2={0} y2={-62} stroke="#8fa0b5" strokeWidth={5} /><rect x={-36} y={38} width={72} height={13} rx={5} fill={OURO} /><rect x={-7} y={50} width={14} height={30} fill="#7a4a20" /></g>}</g>
);
const filaDe = (p: Props) => { const q = obj(obj(p.bruto).fila), a = obj(q.ativa); return { n: num(q.na_fila) ?? (p.g ? meta(p.g, "fila_profundidade") : null), id: str(a.task_id), titulo: str(a.title), modelo: str(a.model), seg: num(a.segundos) }; };
/** De tempos em tempos as três cabeças varrem a fila; devolve onde o olhar está (x) ou null. */
const olhada = (f: number) => { const q = f % 300; return q < 60 || q > 240 ? null : entre(FILA0 - 40, 1090, suave(fase(q, 60, 240))); };
const cerbero: Oficio = {
  placa: "manda na fila de IA", zoom: 1.42, seloEm: { x: 0, y: 46 }, ocioso: "O portão está de pé. Esperando notícia da fila.", feixe: "#f97316", voa: () => null,
  alvo: (p) => (ehArma(p) ? { x: PORTA + 30, y: 206 } : ehRam(p) ? { x: 1170, y: 214 } : { x: 690, y: 244 }),
  Fundo: ({ f }) => <g><Ceu id="cer-c" f={f} cores={["#1a0b1f", "#3b1027", "#7c2d12"]} />{Array.from({ length: 13 }, (_, k) => <polygon key={k} points={`${k * 110 - 60},-60 ${k * 110 + 40},-60 ${k * 110 - 10},${40 + semente(k) * 60}`} fill="#12070f" />)}<path d="M-60,330 Q200,200 420,280 T900,240 T1400,290 V420 H-60 Z" fill="#240d18" /></g>,
  Mundo: (p) => {
    const { f, t, m, g } = p, q = filaDe(p), n = Math.min(12, Math.round(q.n ?? 0)), livre = g ? meta(g, "margem_memoria_16gb") : null, usada = livre === null ? null : Math.max(0.05, Math.min(1, 1 - livre / 16));
    const desde = useDesde(q.id), entra = q.id ? suave(fase(desde, 4, 56)) : 0, olho = olhada(f), na = acao(p), late = na && !ehArma(p) && !ehRam(p) && m.b > 0;
    const falhou = p.e?.desfecho === "falhou", yArma = entre(-160, 60, suave(fase(t, T.chega, T.bate - 8))) + (falhou ? -220 * suave(fase(m.b, 18, 60)) : 92 * fase(m.b, -6, 4));
    return (
      <g>
        <rect x={-100} y={CHAO - 20} width={1600} height={180} fill="#3a1a22" {...L} />{Array.from({ length: 16 }, (_, k) => <path key={k} d={`M${k * 94 - 40},${CHAO} l26,14 l-10,18`} stroke="#f97316" strokeWidth={2.4} fill="none" opacity={0.3 + 0.25 * Math.sin(f / 14 + k)} />)}
        {/* a porta da IA: dentro dela, a tarefa que está rodando agora */}
        <g {...L}><path d={`M${PORTA - 70},${CHAO} V112 Q${PORTA},44 ${PORTA + 70},112 V${CHAO} Z`} fill="#0b0509" /><path d={`M${PORTA - 54},${CHAO} V122 Q${PORTA},70 ${PORTA + 54},122 V${CHAO} Z`} fill={q.id ? "#9a3412" : "#1c0a0a"} /><g transform={`translate(${PORTA - 24} ${CHAO - 2})`}><Chamas f={f} s={q.id ? 1.35 : 0.6} /></g></g>
        {q.id ? <Alma x={entre(FILA0 - 46, PORTA + 18, entra)} y={CHAO + 2} f={f * 1.3} cor="#fde68a" s={1.15} /> : null}
        <Rotulo x={PORTA} y={54} texto="IA LOCAL" tam={13} />
        {/* cancela: fecha com tarefa dentro */}
        <g {...L}><rect x={PORTA + 82} y={CHAO - 74} width={14} height={78} fill="#475569" /><g transform={`rotate(${-70 * (q.id ? Math.sin(Math.PI * fase(desde, 0, 64)) : 1)} ${PORTA + 89} ${CHAO - 58})`}><rect x={PORTA + 89} y={CHAO - 64} width={62} height={12} fill="#fff" />{[0, 1].map((k) => <rect key={k} x={PORTA + 101 + k * 26} y={CHAO - 64} width={13} height={12} fill="#dc2626" stroke="none" />)}</g><circle cx={PORTA + 89} cy={CHAO - 58} r={8} fill={q.id ? "#dc2626" : "#22c55e"} /></g>
        {/* a fila em ordem, atrás da corda; cada alma é uma tarefa esperando */}
        {Array.from({ length: n }, (_, k) => { const x = FILA0 + 14 + k * 41, visto = olho === null ? 0 : Math.max(0, 1 - Math.abs(x - olho) / 46), susto = late ? Math.sin(Math.PI * fase(m.b, k * 2, 16 + k * 2)) * 14 : 0; return (
          <g key={k}><Alma x={x} y={CHAO + 2 - susto - visto * 6} f={visto > 0.2 || late ? 0 : f + k * 9} cor={["#c7d2fe", "#e9d5ff", "#bae6fd"][k % 3]} s={0.86 + visto * 0.14} /><g transform={`translate(${x} ${CHAO - 48 - susto - visto * 8})`} {...L} strokeWidth={1.8}><rect x={-9} y={-7} width={18} height={13} rx={2} fill="#fffaf0" /><text y={3.6} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={10} fill={LINHA} stroke="none">{k + 1}</text></g></g>); })}
        {n > 0 ? <g {...L} strokeWidth={2.6}>{Array.from({ length: Math.ceil(n / 3) + 1 }, (_, k) => <g key={k}><rect x={FILA0 - 8 + k * 123} y={CHAO - 14} width={7} height={36} fill={OURO} /><circle cx={FILA0 - 4.5 + k * 123} cy={CHAO - 16} r={6} fill={OURO} />{k < Math.ceil(n / 3) ? <path d={`M${FILA0 - 4 + k * 123},${CHAO - 8} q61,26 123,0`} fill="none" stroke="#b91c1c" strokeWidth={6} /> : null}</g>)}</g> : null}
        {olho !== null && !na ? <polygon points={`250,150 ${olho - 44},${CHAO + 6} ${olho + 44},${CHAO + 6}`} fill="#fca5a5" opacity={0.2} /> : null}
        {q.n !== null ? <Rotulo x={FILA0 + Math.max(60, n * 20.5)} y={CHAO - 88} texto={q.n === 0 ? "ninguém esperando" : `${Math.round(q.n)} na fila`} tam={15} cor={q.n > 15 ? "#b91c1c" : LINHA} /> : null}
        {q.titulo ? <g transform={`translate(${FILA0 + 150} 120)`}><rect x={-160} y={-24} width={320} height={46} rx={8} fill="#1c0a0a" stroke="#f97316" strokeWidth={3} /><text x={-148} y={-6} fontFamily={SANS} fontWeight={800} fontSize={13} fill="#fde68a">{`Agora na IA: ${curto(q.titulo, 34)}`}</text><text x={-148} y={12} fontFamily={SANS} fontWeight={600} fontSize={12} fill="#fed7aa">{`${q.modelo}${q.seg === null ? "" : q.seg < 90 ? `, há ${Math.round(q.seg)} s` : `, há ${Math.round(q.seg / 60)} min`}`}</text></g> : null}
        {/* zumbi: a tarefa travada que leva a mordida */}
        {ehZumbi(p) && m.ve > 0 && m.b < 20 ? <g opacity={1 - fase(m.b, 2, 18)}><Alma x={690} y={entre(380, CHAO + 4, m.ve)} f={f * 1.7} cor="#84cc16" s={1.8 + Math.max(0, m.b) * 0.05} /></g> : null}
        {ehZumbi(p) && m.b > -10 && m.b < 24 ? (() => { const a = m.b < 0 ? 1 : 1 - freia(fase(m.b, 0, 5)); return <g transform="translate(690 246)" {...L} opacity={1 - fase(m.b, 14, 24)}>{[-1, 1].map((d) => <g key={d} transform={`translate(0 ${d * (14 + a * 66)}) scale(1 ${d})`}><path d="M-74,0 Q0,62 74,0 Z" fill="#1c1030" />{[-54, -32, -10, 12, 34, 54].map((x) => <polygon key={x} points={`${x - 10},2 ${x + 10},2 ${x},-22`} fill="#fff" strokeWidth={2.4} />)}</g>)}</g>; })() : null}
        {late && !ehZumbi(p) ? [0, 8, 16].map((d) => { const k = fase(m.b, d, d + 30); return k > 0 && k < 1 ? <path key={d} d={`M${300 + k * 560},${200 - k * 50} q${40 + k * 30},${50 + k * 50} 0,${100 + k * 100}`} fill="none" stroke="#fb923c" strokeWidth={9 * (1 - k) + 2} opacity={1 - k} strokeLinecap="round" /> : null; }) : null}
        {/* poço de RAM */}
        {usada !== null ? <g><g {...L}><rect x={1126} y={136} width={88} height={166} rx={8} fill="#12070f" /><clipPath id="cer-ram"><rect x={1130} y={140} width={80} height={158} rx={6} /></clipPath><g clipPath="url(#cer-ram)"><path d={`M1120,310 V${298 - 158 * usada} q24,${Math.sin(f / 7) * 8} 48,0 t52,0 V310 Z`} fill="#ea580c" stroke="#fde047" strokeWidth={4} /></g><rect x={1126} y={136} width={88} height={166} rx={8} fill="none" /></g><Rotulo x={1164} y={118} texto={`RAM livre ${livre!.toFixed(1).replace(".", ",")} GB`} tam={12} />
          {ehRam(p) && m.b >= 0 ? <g><rect x={1212} y={250} width={34} height={16} fill="#64748b" {...L} /><circle cx={1232} cy={240} r={13} fill="#b91c1c" {...L} transform={`rotate(${m.b * 9} 1232 240)`} />{p.e?.desfecho !== "semefeito" ? <path d={`M1244,262 q16,4 16,${20 + fase(m.b, 0, 20) * 24}`} stroke="#ea580c" strokeWidth={9} fill="none" strokeLinecap="round" /> : null}</g> : null}
          {ehRam(p) && m.mal > 0.1 ? <Interroga p={{ x: 1234, y: 142 }} f={f} /> : null}</g> : null}
        {ehArma(p) && t < T.fim - 10 ? <g><path d={`M${PORTA + 30},-200 V${yArma - 74}`} stroke="#94a3b8" strokeWidth={6} strokeDasharray="11 5" opacity={m.b > 6 && !falhou ? 0 : 1} /><g transform={`translate(${PORTA + 30} ${yArma}) rotate(${m.b < 0 || falhou ? Math.sin(t / 11) * 5 : 0}) scale(${0.95 - m.sai * 0.6})`} opacity={1 - m.sai}><ArmaGrande f={f} nome={`${p.e?.acao ?? ""} ${p.e?.fato ?? ""}`} /></g></g> : null}
      </g>
    );
  },
  Frente: (p) => {
    const { f, t, m, g } = p, na = acao(p), late = na && t > T.age && m.b < 34, dorme = g !== null && (g.pausado || !g.ativo), q = filaDe(p), olho = olhada(f);
    const pl = dorme ? ["#4f8fc0", "ZZZ"] : q.id ? ["#c0392b", "ESPERE"] : q.n ? ["#2f9e5a", "PASSE"] : ["#4f8fc0", "LIVRE"];
    return <g transform={`translate(${134 + (late ? 22 + Math.abs(Math.sin(t / 3)) * 10 : 0)} 322) scale(1.24)`}><Cerbero f={f} tp={99} pose={dorme ? "dormindo" : m.ok && m.b >= 40 && t < T.recuo ? "feliz" : "normal"} late={late} mira={olho === null ? 0.7 : entre(0.2, 1.4, (olho - 550) / 540)} placa={{ cor: pl[0], texto: pl[1], esc: 1, bal: Math.sin(f / 20) * 4 }} /></g>;
  },
};

// ---------------------------------------------------------------- Atlas: segura a esteira SDLC nas costas
const XE = [318, 528, 740, 952, 1164], YE = 150, COR_E = ["#0ea5e9", "#8b5cf6", "#f59e0b", "#ec4899", "#22c55e"];
const paradaDe = (p: Props) => num(p.e?.extra.parada) ?? 2;
const etapaIdx = (e: string) => Math.max(0, ["card", "coder", "testes", "tech_lead", "aplicado"].indexOf(e === "falhou" ? "testes" : e === "aprovado" ? "aplicado" : e));
const Tabua: React.FC<{ x: number; y: number; texto: string; cor?: string; giro?: number }> = ({ x, y, texto, cor = "#fff7e0", giro = 0 }) => <g transform={`translate(${x} ${y}) rotate(${giro})`} {...L} strokeWidth={3}><path d="M-36,0 V-34 Q0,-52 36,-34 V0 Z" fill={cor} /><text y={-13} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={13} fill={LINHA} stroke="none">{texto}</text></g>;
/** O desenho de cada estação da esteira, em cima da correia. */
const Estacao: React.FC<{ k: number; f: number; ativa: boolean }> = ({ k, f, ativa }) => (
  <g {...L} strokeWidth={3}>
    <path d="M-50,0 V-70 M50,0 V-70" stroke={LINHA} strokeWidth={11} /><path d="M-50,0 V-70 M50,0 V-70" stroke="#efe6d6" strokeWidth={5} /><polygon points="-62,-68 0,-98 62,-68" fill={COR_E[k]} />
    <circle cy={-79} r={7} fill={ativa ? "#fde047" : "#1f2937"} strokeWidth={2.4} />{ativa ? <circle cy={-79} r={15 + Math.sin(f / 5) * 3} fill="#fde047" opacity={0.35} stroke="none" /> : null}
    {k === 1 ? <g transform={`translate(32 -60) rotate(${ativa ? Math.sin(f / 3) * 26 : 0})`}><rect x={-3} y={0} width={6} height={26} fill="#7a4a20" strokeWidth={2} /><rect x={-11} y={-4} width={22} height={10} fill="#94a3b8" strokeWidth={2} /></g> : null}
    {k === 2 ? <g transform="translate(32 -52)"><circle r={10} fill="#e0f2fe" fillOpacity={0.6} strokeWidth={2.6} /><path d="M7,7 l9,10" strokeWidth={4} /></g> : null}
    {k === 4 ? <path d="M26,-40 v-22 l20,6 l-20,7" fill="#fff" strokeWidth={2.2} /> : null}
  </g>
);
const atlas: Oficio = {
  placa: "sustenta a esteira SDLC", ocioso: "Atlas segura a esteira. Esperando o próximo card.", zoom: 1.3, heroiDe: () => null, Frente: () => null, seloEm: { x: 0, y: -62 },
  alvo: (p) => ({ x: XE[p.e?.tipo === "esteira" ? paradaDe(p) : 2], y: 168 }),
  Fundo: ({ f }) => <g><Ceu id="atl-c" f={f} cores={["#0f2a4a", "#2f6f8f", "#f2b880"]} estrelas={18} /><polygon points="-60,360 180,170 420,360" fill="#24465c" /><polygon points="900,360 1130,150 1400,360" fill="#24465c" />{[0, 1, 2, 3, 4, 5, 6].map((k) => <Nuvem key={k} x={((k * 230 + f * 0.25) % 1700) - 180} y={318 + (k % 2) * 14} s={1.3} op={0.9} />)}</g>,
  Mundo: (p) => {
    const { f, t, m, e, g, bruto } = p, sd = obj(obj(bruto).sdlc), ag = obj(sd.agora), mt = obj(sd.metricas), n = g ? meta(g, "erros_aguardando") : null, na = acao(p), est = e?.tipo === "esteira", pa = paradaDe(p), ok = est && e!.desfecho === "resolvido";
    const b = na ? m.b : -1, peso = b >= 0 ? Math.exp(-b / 16) : 0, tomba = b >= 0 && !ok ? Math.sin(b / 3.4) * 2.6 * peso : Math.sin(f / 34) * 0.35, sobe = !est && b >= 0 ? -16 * Math.sin(Math.PI * fase(b, 0, 16)) : 0, dorme = g !== null && (g.pausado || !g.ativo);
    const X = est ? entre(XE[0] - 190, XE[pa], suave(fase(t, 8, T.bate - 6))) : XE[2], cai = est && !ok ? fase(b, 2, 40) : 0, iAg = etapaIdx(str(ag.etapa)), qAg = num(ag.quando), fresco = qAg !== null && Date.now() / 1000 - qAg < 900;
    const a: Atuacao = { mao: { x: 98, y: -242 }, maoE: { x: -98, y: -242 }, testa: b >= 0 && b < 60 && !ok ? -1 : -0.5, boca: b >= 0 && b < 34 ? 0.8 : 0, inclina: -tomba * 1.4, olhar: na ? Math.max(-1, Math.min(1, (X - 740) / 260)) : Math.sin(f / 60), feliz: m.ok && b > 24, dorme };
    const corpo = { y: 474 + (b >= 0 && !ok ? 12 * peso : 0) + sobe * 0.4 + Math.sin(f / 18) * 1.5 };
    return (
      <g>
        <g transform={`translate(740 ${corpo.y}) scale(1.24)`}><Heroi f={f} tr={TRAJES.atlas} a={a} />{!dorme ? [0, 1].map((k) => { const q = ((f + k * 34) % 68) / 68; return <path key={k} d="M0,0 q5,8 0,11 q-5,-3 0,-11 Z" transform={`translate(${k ? 42 : -38} ${-220 + q * 44})`} fill="#9fd8ff" stroke={LINHA} strokeWidth={1.6} opacity={1 - q} />; }) : null}</g>
        <g transform={`translate(0 ${sobe}) rotate(${tomba} 740 ${YE})`}>
          {/* cargas penduradas: os números reais que ele carrega */}
          {n !== null ? <g><path d={`M1010,${YE + 24} V${YE + 66} M1138,${YE + 24} V${YE + 66}`} stroke="#475569" strokeWidth={6} strokeDasharray="8 4" /><g {...L}>{Array.from({ length: Math.min(9, Math.round(n)) }, (_, k) => <Rocha key={k} p={{ x: 1024 + (k % 5) * 25, y: YE + 62 - Math.floor(k / 5) * 20 }} s={0.4} giro={k * 50} cor={["#7c818f", "#8f94a3", "#6d7280"][k % 3]} />)}<path d={`M1000,${YE + 64} H1148 L1134,${YE + 96} H1014 Z`} fill="#8a5a2b" /></g><Rotulo x={1074} y={YE + 82} texto={`${Math.round(n)} erros esperando`} tam={13} cor="#b91c1c" /></g> : null}
          {num(mt.cards) !== null ? <g><path d={`M350,${YE + 24} V${YE + 48} M520,${YE + 24} V${YE + 48}`} stroke="#475569" strokeWidth={5} strokeDasharray="8 4" /><g {...L}><path d={`M330,${YE + 46} H540 V${YE + 98} L435,${YE + 112} L330,${YE + 98} Z`} fill="#059669" /></g><text x={435} y={YE + 68} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={15} fill="#fff">{`${num(mt.cards)} cards em 7 dias`}</text><text x={435} y={YE + 88} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={13} fill="#d1fae5">{`${num(mt.cards_aprovados_pct) ?? 0}% aprovados`}</text></g> : null}
          {/* a esteira */}
          {XE.map((x, k) => <g key={k} transform={`translate(${x} ${YE})`}><Estacao k={k} f={f} ativa={(na && est && Math.abs(X - x) < 60) || (!na && iAg === k && str(ag.alvo) !== "")} /></g>)}
          {est && t < T.fim - 8 ? <g opacity={1 - m.sai}><g transform={`translate(0 ${cai * cai * 190})`}><Tabua x={X + cai * 46} y={YE - 1 - (cai > 0 ? Math.sin(Math.PI * Math.min(1, cai * 1.6)) * 30 : 0)} texto={curto(e!.alvo, 9)} cor={b >= 0 ? (ok ? "#bbf7d0" : "#fecaca") : "#fff7e0"} giro={cai * 150} /></g></g> : null}
          {na && !est && m.ve > 0 && t < T.fim - 10 ? <g opacity={1 - m.sai}><Rocha p={{ x: XE[2], y: entre(-60, YE - 36, m.ve * m.ve) }} s={0.92} quebra={m.ok ? m.pos * 0.9 : 0} texto={e!.alvo ? curto(e!.alvo, 10) : undefined} cor={e!.grave ? "#a8575c" : "#8b8f9c"} /></g> : null}
          <g {...L}><rect x={190} y={YE} width={1110} height={26} rx={13} fill="#334155" />{Array.from({ length: 28 }, (_, k) => { const x = 206 + ((k * 40 + (dorme ? 0 : f * 1.6)) % 1084); return <path key={k} d={`M${x},${YE + 3} l8,10 l-8,10`} stroke="#94a3b8" strokeWidth={3} fill="none" />; })}{XE.map((x) => <circle key={x} cx={x} cy={YE + 13} r={9} fill={OURO} strokeWidth={2.6} />)}</g>
          {XE.map((x, k) => <Rotulo key={k} x={x} y={YE + 13} texto={ESTACOES[k]} tam={13} claro cor={COR_E[k]} />)}
          {!na && str(ag.alvo) ? <Tabua x={XE[iAg]} y={YE - 1} texto={curto(str(ag.alvo), 9)} /> : null}
        </g>
        {!na && str(ag.alvo) && qAg !== null ? <Rotulo x={XE[iAg]} y={34} texto={fresco ? "na esteira agora" : `último card, ${haQuanto(qAg, Date.now() / 1000).toLowerCase()}`} tam={13} cor={fresco ? "#15803d" : LINHA} /> : null}
        {na && est && !ok && b > 4 && b < 90 ? <Interroga p={{ x: XE[pa] + 64, y: 96 }} f={f} sinal="X" /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Arquimedes: os 8 pilares sustentam a cidade dos agentes, que ele monta
export type Pilar = { nome: string; icone: string; score: number };
const pilares = (p: Props) => (obj(p.bruto).pilares as Pilar[] | undefined) ?? [];
const ORDEM = ["socrates", "olimpo", "semideuses", "odisseu", "atlas", "prometeu", "cerbero", "hestia", "conselho_n2", "arquimedes", "egide", "nemesis", "demeter", "argos", "hermes", "mnemosine"];
const PISO_C = 216, posNo = (id: string, nos: No[]) => { const l = ORDEM.filter((o) => nos.some((x) => x.id === o)).concat(nos.map((x) => x.id).filter((x) => !ORDEM.includes(x))), i = l.indexOf(id), m = Math.ceil(l.length / 2); return i < 0 ? null : { x: lado(i % m, m, 404, 1222), y: i < m ? 70 : 152 }; };
const pilarDoEvento = (p: Props, l: Pilar[]) => { const s = p.e?.fato ?? "", i = l.findIndex((q) => q.nome && s.includes(q.nome.slice(0, 14))); return i < 0 ? 3 : i; };
const Engrenagem: React.FC<{ f: number; s?: number }> = ({ f, s = 1 }) => <g transform={`rotate(${f * 7}) scale(${s})`} {...L}>{Array.from({ length: 8 }, (_, k) => <rect key={k} x={-6} y={-30} width={12} height={13} fill="#b8863b" transform={`rotate(${k * 45})`} />)}<circle r={21} fill={OURO} /><circle r={8} fill="#0c4a6e" /></g>;
const STATUS: Record<string, string> = { saudavel: "#22c55e", atencao: "#f59e0b", critico: "#ef4444" };
const arquimedes: Oficio = {
  placa: "constrói a arquitetura", ocioso: "O canteiro está armado. Esperando a medição dos pilares.", zoom: 1.4,
  heroi: TRAJES.arquimedes, mao: ({ f }) => <g transform="translate(0 -16)"><Engrenagem f={f} s={0.9} /></g>, voa: ({ f }) => <Engrenagem f={f * 3} />,
  alvo: (p) => ({ x: lado(pilarDoEvento(p, pilares(p)), Math.max(8, pilares(p).length), 400, 1208), y: 232 }),
  Fundo: ({ f }) => <g><Ceu id="arq-c" f={f} cores={["#3a8fc9", "#b5e3f5", "#fdf0d0"]} /><path d="M-60,330 Q260,200 520,268 T1000,220 T1400,280 V420 H-60 Z" fill="#8fb28a" /><Nuvem x={((f * 0.3) % 1600) - 150} y={50} s={1} op={0.85} /></g>,
  Mundo: (p) => {
    const { f, t, m, e } = p, real = pilares(p), l = real.length ? real : Array.from({ length: 8 }, () => ({ nome: "", icone: "", score: 100 })), x = (k: number) => lado(k, l.length, 400, 1208), na = acao(p), i = na ? pilarDoEvento(p, l) : -1;
    const nos = (obj(p.bruto).nos as No[] | undefined) ?? [], lig = (obj(p.bruto).ligacoes as Ligacao[] | undefined) ?? [], obra = e?.desfecho === "obra" ? str(e.extra.trilha) : "", H = CHAO - 12 - PISO_C - 10;
    const daObra = lig.filter((q) => q.trilha === obra), assenta = [...new Set(daObra.flatMap((q) => [q.de, q.para]))], PN = 22, fimNos = 40 + assenta.length * PN, PL = daObra.length ? Math.min(70, (T.recuo - 20 - fimNos) / daObra.length) : 0, treme = na ? Math.sin(f / 1.8) * m.mal * 1.6 : 0;
    return (
      <g>
        <rect x={-100} y={CHAO - 2} width={1600} height={200} fill="#d8c08e" {...L} /><rect x={340} y={CHAO - 12} width={930} height={16} fill="#efe6d6" {...L} />
        {/* os pilares medidos; onde falta nota, falta pedra e entra escora de madeira */}
        {l.map((q, k) => { const eu = k === i, h = H * (0.3 + 0.7 * Math.min(1, q.score / 100)), cai = eu ? m.mal : 0; return (
          <g key={k}>{q.score < 99 ? <path d={`M${x(k) - 9},${CHAO - 12 - h} V${PISO_C + 8} M${x(k) + 9},${CHAO - 12 - h} V${PISO_C + 8} M${x(k) - 9},${PISO_C + 12} L${x(k) + 9},${CHAO - 16 - h}`} stroke="#8a5a2b" strokeWidth={5} /> : null}
            <g transform={`rotate(${Math.sin(f / 2.4) * cai * 2} ${x(k)} ${CHAO - 12})`}><Coluna x={x(k)} y={CHAO - 12} h={h - 8} w={36} cor={eu && cai > 0.3 ? "#f3c9b4" : "#efe6d6"} /></g>
            {real.length ? <Rotulo x={x(k)} y={CHAO + 4} texto={`${Math.round(q.score)}%`} tam={13} claro cor={q.score >= 80 ? "#15803d" : q.score >= 50 ? "#b45309" : "#b91c1c"} /> : null}</g>); })}
        <g transform={`translate(0 ${treme})`}>
          <g {...L}><rect x={342} y={PISO_C - 4} width={926} height={14} fill="#f7f0e2" /><rect x={352} y={128} width={906} height={8} fill="#e2d3b2" strokeWidth={2.6} /></g>
          {/* ligações: as da obra são traçadas uma a uma, com o rótulo real */}
          {lig.map((q, k) => { const a = posNo(q.de, nos), b = posNo(q.para, nos); if (!a || !b) return null; const j = daObra.indexOf(q), k1 = j < 0 ? 1 : suave(fase(t, fimNos + j * PL, fimNos + j * PL + PL * 0.5)), c = TRILHAS[q.trilha]?.cor ?? "#64748b", mx = (a.x + b.x) / 2, my = Math.min(a.y, b.y) - (Math.abs(a.x - b.x) > 200 ? 46 : 26), d = `M${a.x},${a.y - 6} Q${mx},${my} ${b.x},${b.y - 6}`, s = ((f + k * 23) % 90) / 90; return k1 <= 0 ? null : (
            <g key={k} opacity={obra && j < 0 ? 0.12 : 0.9}><path d={d} fill="none" stroke={LINHA} strokeWidth={8} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k1} /><path d={d} fill="none" stroke={c} strokeWidth={4.5} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - k1} />
              {k1 >= 1 ? <circle cx={(1 - s) ** 2 * a.x + 2 * s * (1 - s) * mx + s * s * b.x} cy={(1 - s) ** 2 * (a.y - 6) + 2 * s * (1 - s) * my + s * s * (b.y - 6)} r={5} fill="#fff" stroke={LINHA} strokeWidth={2} /> : null}</g>); })}
          {/* os agentes: rosto de cada um, assentado pelo guindaste */}
          {nos.map((q, k) => { const a = posNo(q.id, nos); if (!a) return null; const j = assenta.indexOf(q.id), d = obra && j >= 0 ? fase(t, 40 + j * PN, 40 + j * PN + PN) : 1, y = a.y - (1 - d * d) * 230, quica = d >= 1 && obra && j >= 0 ? Math.sin(Math.PI * fase(t, 40 + (j + 1) * PN, 50 + (j + 1) * PN)) * 5 : 0; return (
            <g key={q.id} opacity={obra && j < 0 ? 0.4 : 1}>{d < 1 && d > 0 ? <path d={`M${a.x},-200 V${y - 30}`} stroke={LINHA} strokeWidth={3.5} /> : null}
              <g transform={`translate(${a.x} ${y - quica}) scale(0.56)`}><Rosto id={q.id} f={f + k * 17} clip={`arq-${q.id}`} h={{ olhar: Math.sin(f / 50 + k), feliz: j >= 0 && t > fimNos }} /></g>
              <g transform={`translate(${a.x} ${y + 40 - quica})`}><rect x={-39} y={-7} width={78} height={15} rx={3} fill="#fffaf0" stroke={STATUS[q.status] ?? LINHA} strokeWidth={2.6} /><text y={4.5} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={11} fill={LINHA}>{curto(q.nome.replace(/\s*\(.*\)/, "").replace(/^\d+\s+/, ""), 12)}</text></g></g>); })}
          {daObra.map((q, j) => { const ini = fimNos + j * PL; if (t < ini || t >= ini + PL || t > T.recuo) return null; const a = posNo(q.de, nos), b = posNo(q.para, nos); if (!a || !b) return null; return <g key={j}><Rotulo x={Math.max(470, Math.min(1140, (a.x + b.x) / 2))} y={12} texto={q.rotulo} tam={16} claro cor={TRILHAS[q.trilha]?.cor ?? "#334155"} /></g>; })}
        </g>
        {/* guindaste trazendo a pedra que falta */}
        {i >= 0 && m.sai < 1 ? <g opacity={1 - m.sai} transform={`translate(${entre(1330, x(i) + 46, m.ve)} ${252 - Math.sin(t / 9) * 3 + (m.b >= 0 && !m.ok ? 18 : 0)})`} {...L}><rect x={-22} y={-18} width={44} height={36} fill="#fff8ea" />{[-11, 0, 11].map((q) => <line key={q} x1={q} x2={q} y1={-14} y2={14} stroke="#c8b99a" strokeWidth={3} />)}</g> : null}
        {i >= 0 && m.mal > 0.2 ? <Interroga p={{ x: x(i) + 4, y: 196 }} f={f} /> : null}
      </g>
    );
  },
};
export const TITAS: Record<string, Oficio> = { cerbero, atlas, arquimedes };
