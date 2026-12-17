import React from "react";
import { Cerbero } from "../../cerbero";
import { LINHA, SANS } from "../Palco";
import { entre, estala, fase, freia, suave, type Pt } from "../cinema";
import { detalhe, meta, SEV } from "../dados";
import { T, type Oficio, type Props } from "./CenaOficio";
import { arr, num, obj, str } from "./logs";
import { Anfora, Ceu, Chamas, Coluna, corDaApp, curto, Interroga, L, Nuvem, OURO, Papiro, Rocha, Rotulo, semente, Templo } from "./pecas";

const CHAO = 302;
const sevDe = (p: Props, id: string) => p.g?.slos.find((s) => s.id === id)?.sev ?? "ok";
const v0 = (n: number | null, pad: number) => (n === null ? pad : n);
/** As apps reais do Gateway; enquanto o Panteão não chega, templos sem nome. */
const apps6 = (p: Props) => (p.apps.length ? p.apps.slice(0, 6) : ["", "", "", "", ""]);
const daApp = (p: Props) => { const l = apps6(p), s = `${p.e?.app ?? ""} ${p.e?.alvo ?? ""} ${p.e?.fato ?? ""}`, i = l.findIndex((a) => a !== "" && s.includes(a)); return i < 0 ? Math.min(2, l.length - 1) : i; };
const lado = (k: number, n: number, a = 360, b = 1200) => (n <= 1 ? (a + b) / 2 : a + (k * (b - a)) / (n - 1));
const ilumina = (p: Props, x: number) => (p.m.varre > 0 && p.m.varre < 1 ? Math.max(0, 1 - Math.abs(x - entre(330, 1240, p.m.varre)) / 90) : 0);

// ---------------------------------------------------------------- Cérbero: o portão do Hades, a fila de almas e o poço de RAM
const ehArma = (p: Props) => /arma/.test(p.e?.tipo ?? ""), ehRam = (p: Props) => /ram|memoria|latencia/.test(p.e?.tipo ?? ""), ehZumbi = (p: Props) => /zumbi|travada|derrubar|reserva/.test(p.e?.tipo ?? "");
const Alma: React.FC<{ x: number; y: number; f: number; cor?: string; s?: number; olho?: boolean }> = ({ x, y, f, cor = "#c7d2fe", s = 1, olho = true }) => (
  <g transform={`translate(${x} ${y + Math.sin(f / 9) * 4}) scale(${s})`} {...L} strokeWidth={3}><path d={`M-17,0 C-19,-44 19,-44 17,0 l-6,${-6 + Math.sin(f / 5) * 2} l-6,7 l-5,-7 l-5,7 l-6,-7 Z`} fill={cor} />{olho ? <g fill={LINHA} stroke="none"><circle cx={-6} cy={-20} r={3} /><circle cx={6} cy={-20} r={3} /><ellipse cy={-11} rx={3} ry={2.4} /></g> : null}</g>
);
const ArmaGrande: React.FC<{ f: number; nome: string }> = ({ f, nome }) => (
  <g {...L}>{/martelo|clava/i.test(nome) ? <g><rect x={-7} y={-30} width={14} height={100} fill="#7a4a20" /><rect x={-48} y={-76} width={96} height={52} rx={6} fill="#b8863b" /><path d="M-40,-66 H30" stroke="#fde68a" strokeWidth={6} strokeLinecap="round" /></g>
    : /fa[ií]sca|arco|adaga/i.test(nome) ? <g><circle r={34 + Math.sin(f / 4) * 4} fill="#fde047" opacity={0.35} stroke="none" /><polygon points="0,-56 13,-13 54,0 13,13 0,56 -13,13 -54,0 -13,-13" fill="#fde047" /></g>
    : <g><polygon points="-14,40 14,40 12,-66 0,-92 -12,-66" fill="#dbe4ee" /><line x1={0} y1={30} x2={0} y2={-62} stroke="#8fa0b5" strokeWidth={5} /><rect x={-36} y={38} width={72} height={13} rx={5} fill={OURO} /><rect x={-7} y={50} width={14} height={30} fill="#7a4a20" /></g>}</g>
);
const cerbero: Oficio = {
  placa: "porteiro da fila", zoom: 1.5, seloEm: { x: 0, y: 46 }, ocioso: "O portão está de pé. Esperando notícia da fila.", feixe: "#f97316", voa: () => null,
  alvo: (p) => (ehArma(p) ? { x: 800, y: 206 } : ehRam(p) ? { x: 1150, y: 214 } : { x: 600, y: 250 }),
  Fundo: ({ f }) => <g><Ceu id="cer-c" f={f} cores={["#1a0b1f", "#3b1027", "#7c2d12"]} />{Array.from({ length: 13 }, (_, k) => <polygon key={k} points={`${k * 110 - 60},-60 ${k * 110 + 40},-60 ${k * 110 - 10},${50 + semente(k) * 80}`} fill="#12070f" />)}<path d="M-60,330 Q200,200 420,280 T900,240 T1400,290 V420 H-60 Z" fill="#240d18" /></g>,
  Mundo: (p) => {
    const { f, t, m, g } = p, fila = meta(g, "fila_profundidade"), n = Math.min(12, v0(fila, 0)), livre = meta(g, "margem_memoria_16gb"), usada = livre === null ? null : Math.max(0.05, Math.min(1, 1 - livre / 16));
    const late = !ehArma(p) && !ehRam(p) && p.e?.desfecho !== "ronda" && m.b > 0, anda = late && m.ok ? freia(fase(m.b, 0, 60)) * 70 : 0, arma = ehArma(p), falhou = p.e?.desfecho === "falhou";
    const desce = suave(fase(t, T.chega, T.bate - 8)), yArma = entre(-160, 60, desce) + (falhou ? -220 * suave(fase(m.b, 18, 60)) : 92 * Math.min(1, fase(m.b, -6, 4))), nomeArma = `${p.e?.acao ?? ""} ${p.e?.fato ?? ""}`;
    return (
      <g>
        <rect x={-100} y={CHAO - 20} width={1600} height={180} fill="#3a1a22" {...L} />{Array.from({ length: 16 }, (_, k) => <path key={k} d={`M${k * 94 - 40},${CHAO} l26,14 l-10,18`} stroke="#f97316" strokeWidth={2.4} fill="none" opacity={0.3 + 0.25 * Math.sin(f / 14 + k)} />)}
        {/* portão do oráculo, onde a IA trabalha */}
        <g {...L}><path d={`M896,${CHAO} V120 Q960,52 1024,120 V${CHAO} Z`} fill="#0b0509" /><path d={`M912,${CHAO} V128 Q960,76 1008,128 V${CHAO} Z`} fill="#7c2d12" /><g transform={`translate(960 ${CHAO - 4})`}><Chamas f={f} s={1.5} /></g>
          {[-1, 1].map((d) => <g key={d} transform={`translate(${960 + d * 60} 0) scale(${d} 1)`}><path d={`M0,${CHAO} V124 l26,-14 V${CHAO} Z`} fill="#1f2937" />{[0, 1, 2, 3, 4].map((j) => <circle key={j} cx={13} cy={144 + j * 34} r={3.6} fill="#94a3b8" strokeWidth={1.6} />)}</g>)}<Rotulo x={960} y={70} texto="FILA DE IA" tam={13} /></g>
        {/* as almas na fila: uma por tarefa, até 12 */}
        {Array.from({ length: n }, (_, k) => <Alma key={k} x={866 - k * 42 + anda - (late ? Math.sin(Math.PI * fase(m.b, k * 2, 14 + k * 2)) * 12 : 0)} y={CHAO + 4 + (k % 2) * 6} f={f + k * 9} cor={["#c7d2fe", "#e9d5ff", "#bae6fd"][k % 3]} s={0.86} />)}
        {fila !== null ? <Rotulo x={866 - Math.max(0, n - 1) * 21} y={CHAO - 66} texto={fila === 0 ? "fila vazia" : `${Math.round(fila)} na fila`} tam={14} cor={sevDe(p, "fila_profundidade") === "bad" ? "#b91c1c" : LINHA} /> : null}
        {/* zumbi: a tarefa travada que leva a mordida */}
        {ehZumbi(p) && m.ve > 0 && m.b < 20 ? <g opacity={1 - fase(m.b, 2, 18)}><Alma x={600} y={entre(380, CHAO + 4, m.ve)} f={f * 1.7} cor="#84cc16" s={1.7 + Math.max(0, m.b) * 0.05} /><Interroga p={{ x: 600, y: 196 }} f={f} sinal="Z" cor="#4d7c0f" /></g> : null}
        {ehZumbi(p) && m.b > -10 && m.b < 24 ? (() => { const a = m.b < 0 ? 1 : 1 - freia(fase(m.b, 0, 5)); return <g transform="translate(600 252)" {...L} opacity={1 - fase(m.b, 14, 24)}>{[-1, 1].map((d) => <g key={d} transform={`translate(0 ${d * (14 + a * 66)}) scale(1 ${d})`}><path d="M-74,0 Q0,62 74,0 Z" fill="#1c1030" />{[-54, -32, -10, 12, 34, 54].map((x) => <polygon key={x} points={`${x - 10},2 ${x + 10},2 ${x},-22`} fill="#fff" strokeWidth={2.4} />)}</g>)}</g>; })() : null}
        {late && !ehZumbi(p) ? [0, 8, 16].map((d) => { const q = fase(m.b, d, d + 30); return q > 0 && q < 1 ? <path key={d} d={`M${430 + q * 430},${210 - q * 60} q${40 + q * 30},${50 + q * 60} 0,${100 + q * 110}`} fill="none" stroke="#fb923c" strokeWidth={9 * (1 - q) + 2} opacity={1 - q} strokeLinecap="round" /> : null; }) : null}
        {/* poço de RAM: lava sobe com a memória usada */}
        {usada !== null ? <g><g {...L}><rect x={1104} y={128} width={92} height={174} rx={8} fill="#12070f" /><clipPath id="cer-ram"><rect x={1108} y={132} width={84} height={166} rx={6} /></clipPath><g clipPath="url(#cer-ram)"><path d={`M1100,310 V${298 - 166 * usada} q24,${Math.sin(f / 7) * 8} 48,0 t52,0 V310 Z`} fill="#ea580c" stroke="#fde047" strokeWidth={4} />{[0, 1, 2].map((k) => { const q = ((f + k * 22) % 66) / 66; return <circle key={k} cx={1124 + k * 24} cy={296 - q * 150 * usada} r={5 * (1 - q) + 1} fill="#fde047" stroke="none" />; })}</g><rect x={1104} y={128} width={92} height={174} rx={8} fill="none" /></g><Rotulo x={1150} y={110} texto={`RAM livre ${livre!.toFixed(1).replace(".", ",")} GB`} tam={12} />
          {ehRam(p) && m.b >= 0 ? <g><rect x={1196} y={250} width={34} height={16} fill="#64748b" {...L} /><circle cx={1216} cy={240} r={13} fill="#b91c1c" {...L} transform={`rotate(${m.b * 9} 1216 240)`} />{p.e?.desfecho !== "semefeito" ? <path d={`M1228,262 q16,4 16,${20 + fase(m.b, 0, 20) * 24}`} stroke="#ea580c" strokeWidth={9} fill="none" strokeLinecap="round" /> : null}</g> : null}
          {ehRam(p) && m.mal > 0.1 ? <Interroga p={{ x: 1218, y: 132 }} f={f} /> : null}</g> : null}
        {/* arma nova descendo na corrente */}
        {arma && t < T.fim - 10 ? <g><path d={`M800,-200 V${yArma - 74}`} stroke="#94a3b8" strokeWidth={6} strokeDasharray="11 5" opacity={m.b > 6 && !falhou ? 0 : 1} /><g transform={`translate(800 ${yArma}) rotate(${m.b < 0 || falhou ? Math.sin(t / 11) * 5 : 0}) scale(${0.95 - m.sai * 0.6})`} opacity={1 - m.sai}><ArmaGrande f={f} nome={nomeArma} /></g></g> : null}
      </g>
    );
  },
  Frente: (p) => {
    const { f, t, m, g } = p, bravo = p.e !== null && p.e.desfecho !== "ronda" && t > T.age && m.b < 40, feliz = m.ok && m.b >= 40 && t < T.recuo, dorme = g !== null && (g.pausado || !g.ativo), fila = g ? meta(g, "fila_profundidade") : null;
    const pl = dorme ? ["#4f8fc0", "ZZZ"] : fila === null ? ["#64748b", "FILA"] : fila === 0 ? ["#4f8fc0", "LIVRE"] : fila <= 6 ? ["#2f9e5a", "SIGA"] : fila <= 15 ? ["#e0a020", "AGUARDE"] : ["#c0392b", "PARE"];
    return <g><g transform={`translate(${138 + (bravo ? Math.sin(Math.PI * fase(t, T.age, T.bate + 24)) * 34 : 0)} 322) scale(1.24)`}><Cerbero f={f} tp={99} pose={dorme ? "dormindo" : bravo ? "susto" : feliz ? "feliz" : "normal"} placa={{ cor: pl[0], texto: pl[1], esc: 1, bal: Math.sin(f / 20) * 4 }} /></g></g>;
  },
};

// ---------------------------------------------------------------- Atlas: segura o céu e quebra as pedras de erro
const PUNHO: React.FC<{ f: number }> = ({ f }) => <g transform={`rotate(${f * 22})`} {...L}><path d="M-22,-12 Q-22,-24 -8,-24 H14 Q26,-22 24,-4 V10 Q22,24 4,24 H-12 Q-26,20 -22,-12 Z" fill="#e8b48a" /><path d="M-10,-22 V-6 M2,-22 V-6 M14,-20 V-6 M-20,6 H6" fill="none" strokeWidth={3} /></g>;
const atlas: Oficio = {
  placa: "quebra erros da esteira", ocioso: "A montanha está quieta. Esperando o próximo erro da esteira.",
  heroi: { manto: "#059669", cabelo: "#5a3210", barba: true, nu: true, pele: "#e8b48a", cabeca: "diadema" }, voa: PUNHO, volta: true,
  atras: ({ f }) => <g transform="translate(-74 -214) scale(0.86)" {...L}><circle r={62} fill="#1e3a8a" /><g fill="none" stroke="#93c5fd" strokeWidth={2.4} opacity={0.8}><ellipse rx={62} ry={20} /><ellipse rx={20 + Math.sin(f / 30) * 16} ry={62} /></g>{[0, 1, 2, 3, 4, 5, 6].map((k) => <circle key={k} cx={Math.cos(k * 2.3 + f / 200) * (18 + k * 5)} cy={Math.sin(k * 2.3 + f / 200) * (18 + k * 5)} r={k % 2 ? 2.4 : 3.6} fill="#fde68a" stroke="none" />)}<path d="M-44,-30 A54 54 0 0 1 -8,-53" fill="none" stroke="#dbeafe" strokeWidth={6} strokeLinecap="round" /></g>,
  alvo: () => ({ x: 770, y: 246 }),
  Fundo: ({ f }) => <g><Ceu id="atl-c" f={f} cores={["#0f2a4a", "#2f6f8f", "#f2b880"]} estrelas={16} /><polygon points="300,340 640,60 820,200 1000,20 1420,340" fill="#24465c" /><polygon points="640,60 690,100 640,112 600,94" fill="#e2f1f7" /><polygon points="1000,20 1060,66 1000,84 948,62" fill="#e2f1f7" /></g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, n = g ? meta(g, "erros_aguardando") : null, rola = fase(t, T.chega, T.close + 6), falhou = e?.desfecho === "falhou", fila = e?.desfecho === "tarefa";
    const px = entre(1240, 770, suave(rola)), py = entre(40, 248, rola * rola) - Math.abs(Math.sin(rola * Math.PI * 3)) * 30 * (1 - rola), vaiForno = fila ? suave(fase(m.b, 4, 60)) : 0;
    return (
      <g>
        <path d={`M-100,${CHAO - 8} H900 L1060,180 L1160,120 L1500,20 V500 H-100 Z`} fill="#5b6b52" {...L} /><path d={`M-100,${CHAO - 8} H900 L1060,180 L1160,120 L1500,20`} fill="none" stroke="#9ab973" strokeWidth={9} strokeLinejoin="round" />
        {/* pilha de erros que ainda esperam: o número é o real */}
        {Array.from({ length: Math.min(10, v0(n, 0)) }, (_, k) => <Rocha key={k} p={{ x: 1112 + (k % 5) * 40 - Math.floor(k / 5) * 8, y: 270 - Math.floor(k / 5) * 34 + (k % 2) * 5 }} s={0.52} giro={k * 50} cor={["#7c818f", "#8f94a3", "#6d7280"][k % 3]} />)}
        {n !== null ? <Rotulo x={1190} y={196} texto={`${Math.round(n)} erros esperando`} tam={13} /> : null}
        {/* a forja da fila de IA */}
        <g transform={`translate(972 ${CHAO - 4})`} {...L}><path d="M-44,0 V-56 Q0,-92 44,-56 V0 Z" fill="#7f1d1d" /><path d="M-26,0 V-34 Q0,-56 26,-34 V0 Z" fill="#1c0a0a" /><g transform={`translate(0 -2) scale(${0.7 + vaiForno * 0.5})`}><Chamas f={f} /></g><Rotulo x={0} y={-98} texto="fila de IA" tam={11} /></g>
        {Array.from({ length: 9 }, (_, k) => <path key={k} d={`M${340 + k * 64},${CHAO - 8} q4,-14 8,0 q6,-18 8,0`} stroke="#9ab973" strokeWidth={3} fill="none" />)}
        {e && e.desfecho !== "ronda" && m.ve > 0 && t < T.fim - 12 ? <g opacity={1 - m.sai}><ellipse cx={px} cy={CHAO - 6} rx={46} ry={8} fill="#000" opacity={0.25 * rola} /><Rocha p={{ x: entre(px, 972, vaiForno), y: entre(py, 280, vaiForno) - Math.sin(Math.PI * vaiForno) * 70 - (falhou ? Math.abs(Math.sin(fase(m.b, 0, 30) * Math.PI * 2)) * 16 : 0) }} s={1.25 * (1 - vaiForno * 0.75)} giro={(1 - rola) * -560} quebra={m.ok ? m.pos : 0} texto={e.alvo ? curto(e.alvo, 12) : undefined} cor={e.grave ? "#a8575c" : "#8b8f9c"} />{m.ok && m.b > 0 && m.b < 40 ? Array.from({ length: 10 }, (_, k) => <rect key={k} x={770 + Math.cos(k * 0.63) * m.b * 4.4} y={240 + Math.sin(k * 0.63) * m.b * 2.6 + m.b * m.b * 0.07} width={10} height={9} fill="#6d7280" {...L} strokeWidth={2} transform={`rotate(${m.b * 12} 770 240)`} />) : null}</g> : null}
        {p.m.varre > 0 ? <Interroga p={{ x: entre(400, 1180, p.m.varre), y: 150 }} f={f} sinal="?" cor="#059669" /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Hermes: correio entre as ilhas das apps
const Carta: React.FC<{ f: number; asas?: boolean; cor?: string }> = ({ f, asas = true, cor = "#fff7e0" }) => <g {...L} strokeWidth={2.8}>{asas ? [-1, 1].map((d) => <path key={d} d={`M${d * 18},-4 q${d * 20},${-24 + Math.sin(f / 2) * 12} ${d * 42},-6 q${-d * 8},6 ${-d * 16},6 q${-d * 8},4 ${-d * 26},8 Z`} fill="#fff" />) : null}<rect x={-22} y={-15} width={44} height={30} rx={2} fill={cor} /><path d="M-22,-15 L0,5 L22,-15" fill="none" /><circle cy={5} r={5} fill="#dc2626" strokeWidth={2} /></g>;
const hermes: Oficio = {
  placa: "correio do Olimpo", ocioso: "As rotas estão livres. Nenhuma notícia do correio ainda.",
  heroi: { manto: "#0891b2", cabelo: "#a16207", cabeca: "petaso", tunica: "#f8fafc" },
  mao: ({ f }) => <g {...L}><line x1={0} y1={34} x2={0} y2={-60} stroke={LINHA} strokeWidth={9} strokeLinecap="round" /><line x1={0} y1={34} x2={0} y2={-60} stroke={OURO} strokeWidth={5} strokeLinecap="round" />{[-1, 1].map((d) => <g key={d}><path d={`M0,22 C${d * 18},10 ${-d * 18},-6 0,-18 C${d * 15},-28 ${-d * 8},-38 ${d * 10},-44`} fill="none" stroke="#0e7490" strokeWidth={4.5} /><path d={`M0,-54 q${d * 16},${-18 + Math.sin(f / 4) * 5} ${d * 32},-4 q${-d * 12},5 ${-d * 32},12 Z`} fill="#fff" strokeWidth={2.4} /></g>)}</g>,
  voa: ({ f }) => <Carta f={f} />, alvo: () => ({ x: 770, y: 206 }),
  Fundo: ({ f }) => <g><Ceu id="her-c" f={f} cores={["#2b7fc4", "#8fd0f2", "#fde9c4"]} /><circle cx={1010} cy={64} r={40} fill="#fff3b0" />{[0, 1, 2, 3, 4].map((k) => <Nuvem key={k} x={((k * 330 + f * (0.3 + k * 0.07)) % 1700) - 180} y={50 + (k * 67) % 190} s={0.8 + (k % 3) * 0.3} op={0.75} />)}</g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, l = apps6(p), pos = (k: number): Pt => ({ x: lado(k, l.length), y: k % 2 ? 250 : 150 }), falhos = g ? meta(g, "wh_falhos") : null, parada = detalhe(g, "apps_disponiveis");
    const quebrada = m.mal > 0.05 && m.b < 0, destino = pos(Math.min(l.length - 1, 4)), voa = m.ok ? suave(fase(m.b, 10, 70)) : 0, cai = e?.desfecho === "falhou" ? fase(m.b, 6, 50) : 0;
    return (
      <g>
        {l.slice(1).map((_, k) => { const a = pos(k), b = pos(k + 1), q = ((f + k * 37) % 150) / 150; return <g key={k}><path d={`M${a.x},${a.y - 50} Q${(a.x + b.x) / 2},${Math.min(a.y, b.y) - 120} ${b.x},${b.y - 50}`} fill="none" stroke="#fff" strokeWidth={3} strokeDasharray="3 10" strokeLinecap="round" opacity={0.85} />{p.m.mal < 0.1 ? <g transform={`translate(${(1 - q) ** 2 * a.x + 2 * q * (1 - q) * ((a.x + b.x) / 2) + q * q * b.x} ${(1 - q) ** 2 * (a.y - 50) + 2 * q * (1 - q) * (Math.min(a.y, b.y) - 120) + q * q * (b.y - 50)}) scale(0.55)`}><Carta f={f + k * 9} /></g> : null}</g>; })}
        {l.map((a, k) => { const q = pos(k), b = ilumina(p, q.x); return <g key={k} transform={`translate(0 ${Math.sin(f / 24 + k) * 5})`}><Nuvem x={q.x} y={q.y + 12} s={1.15} /><Templo x={q.x} y={q.y} s={0.86 + b * 0.16} cor={a ? corDaApp(a) : "#94a3b8"} f={f} /><g opacity={1}><Rotulo x={q.x} y={q.y + 22} texto={a || "app"} tam={12} /></g>{b > 0.4 ? <text x={q.x} y={q.y - 92} textAnchor="middle" fontSize={26 * b} fill="#16a34a" stroke="#fff" strokeWidth={2} paintOrder="stroke">✓</text> : null}</g>; })}
        {e && e.desfecho !== "ronda" && m.ve > 0 ? <g opacity={1 - m.sai}>
          <g opacity={m.ve * (1 - (m.ok ? m.pos : 0))}><Nuvem x={770} y={176} s={1.7} cor="#475569" /><Nuvem x={748} y={160} s={1.2} cor="#64748b" />{f % 46 < 7 ? <polygon points="790,190 812,190 800,214 818,214 780,262 792,226 776,226" fill="#fde047" {...L} strokeWidth={2.5} /> : null}</g>
          <g transform={`translate(${entre(770, destino.x, voa)} ${entre(212, destino.y - 60, voa) - Math.sin(Math.PI * voa) * 60 + cai * 150 + Math.sin(f / 10) * 4}) rotate(${quebrada ? Math.sin(f / 4) * 14 : cai * 240}) scale(${1.7 * m.ve * (1 - voa * 0.6)})`}><Carta f={f} asas={m.ok && m.b > 0} cor={m.ok && m.b > 0 ? "#fff7e0" : "#fecaca"} />{!(m.ok && m.b > 0) ? <path d="M-12,-10 L10,12 M12,-10 L-10,12" stroke="#dc2626" strokeWidth={5} strokeLinecap="round" /> : null}</g>
          {falhos ? <Rotulo x={860} y={172} texto={`${Math.round(falhos)} sem entregar`} tam={12} cor="#b91c1c" /> : null}
        </g> : null}
        {parada ? <Rotulo x={1160} y={78} texto={`apps ${parada}`} tam={12} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Héstia: a casa, a lareira e as três ânforas de armazenamento
const qualAnfora = (p: Props) => (/postgres|pg/.test(p.e?.tipo ?? "") ? 1 : /backup/.test(p.e?.tipo ?? "") ? 2 : 0);
const XA = [560, 780, 1000];
const hestia: Oficio = {
  placa: "guardiã da despensa", ocioso: "A lareira está acesa. Esperando a medição do disco.",
  heroi: { manto: "#d97706", cabelo: "#7c2d12", estilo: "coque", cabeca: "veu", tunica: "#fff3da" },
  mao: ({ f }) => <g {...L}><path d="M-20,-8 H20 Q16,12 0,12 Q-16,12 -20,-8 Z" fill="#b8863b" /><g transform="translate(0 -6)"><Chamas f={f} s={0.62} /></g></g>,
  voa: ({ f }) => <g><circle r={20} fill="#fbbf24" opacity={0.4} /><g transform="translate(0 14)"><Chamas f={f} s={0.6} /></g></g>, alvo: (p) => ({ x: XA[qualAnfora(p)], y: 206 }), zoom: 1.36,
  Fundo: ({ f }) => <g><rect x={-300} y={-200} width={1900} height={800} fill="#7c3f24" />{Array.from({ length: 44 }, (_, k) => <rect key={k} x={-120 + (k % 11) * 130 + (Math.floor(k / 11) % 2) * 60} y={-20 + Math.floor(k / 11) * 70} width={118} height={58} rx={5} fill={k % 3 ? "#8b4a2b" : "#965533"} />)}<circle cx={330} cy={230} r={240 + Math.sin(f / 6) * 8} fill="#fbbf24" opacity={0.16} /></g>,
  Mundo: (p) => {
    const { f, m, e, g } = p, qual = e && e.desfecho !== "ronda" ? qualAnfora(p) : -1;
    const ssd = g ? meta(g, "ssd_uso_pct") : null, livre = g ? meta(g, "ssd_livre_gb") : null, pg = g ? meta(g, "pg_total_mb") : null, bk = g ? meta(g, "backup_idade_h") : null, porSev = (id: string) => ({ ok: 0.5, warn: 0.82, bad: 0.97 })[sevDe(p, id)];
    const dados = [{ n: "DISCO", v: ssd === null ? "sem medida" : `${Math.round(ssd)}% usado`, q: ssd === null ? 0.4 : ssd / 100, c: "#0ea5e9", d: livre === null ? "" : `${Math.round(livre)} GB livres` }, { n: "BANCOS", v: pg === null ? "sem medida" : `${(pg / 1024).toFixed(1).replace(".", ",")} GB`, q: porSev("pg_total_mb"), c: "#8b5cf6", d: "PostgreSQL" }, { n: "BACKUP", v: bk === null ? "sem medida" : /sem registro/.test(detalhe(g, "backup_idade_h")) ? "sem registro" : bk < 1 ? "menos de 1 h" : `há ${Math.round(bk)} h`, q: /sem registro/.test(detalhe(g, "backup_idade_h")) ? 0.08 : porSev("backup_idade_h"), c: "#22c55e", d: "última cópia" }];
    return (
      <g>
        <rect x={-100} y={CHAO - 10} width={1600} height={200} fill="#c98e58" {...L} />{Array.from({ length: 14 }, (_, k) => <line key={k} x1={k * 110} y1={CHAO - 8} x2={k * 110 - 40} y2={CHAO + 70} stroke="#a06a3c" strokeWidth={3} />)}
        <g {...L}><rect x={430} y={62} width={700} height={14} fill="#5b3417" />{[460, 1100].map((x) => <path key={x} d={`M${x},76 l0,26 l-18,-26 Z`} fill="#5b3417" />)}{Array.from({ length: 9 }, (_, k) => <g key={k} transform={`translate(${470 + k * 78} 62)`}>{k % 3 === 0 ? <path d="M-14,0 V-22 Q0,-34 14,-22 V0 Z" fill="#c2622d" /> : k % 3 === 1 ? <g><rect x={-18} y={-12} width={36} height={12} rx={6} fill="#f4e2b4" /><rect x={-14} y={-24} width={30} height={12} rx={6} fill="#e9cf94" /></g> : <path d="M-12,0 L-16,-18 H16 L12,0 Z" fill="#65a30d" />}</g>)}</g>
        {/* lareira */}
        <g transform={`translate(372 ${CHAO})`} {...L}><path d="M-58,0 V-92 H58 V0 Z" fill="#78716c" /><path d="M-40,0 V-60 Q0,-92 40,-60 V0 Z" fill="#1c0f0a" /><g transform="translate(0 -4)"><Chamas f={f} s={1.05} /></g><rect x={-66} y={-106} width={132} height={16} fill="#a8a29e" /></g>
        {dados.map((d, k) => {
          const eu = k === qual, cheia = eu && m.ve > 0 ? entre(d.q, m.ok ? Math.max(0.3, d.q - 0.25) : Math.max(d.q, 0.97), m.ok ? m.pos * (1 - m.sai) : m.ve * (1 - m.sai)) : d.q, b = ilumina(p, XA[k]);
          return <g key={k}><ellipse cx={XA[k]} cy={CHAO + 4} rx={58} ry={9} fill="#000" opacity={0.25} /><Anfora id={`hes-${k}`} x={XA[k]} y={CHAO} s={1.02 + b * 0.06} nivel={cheia} cor={d.c} f={f + k * 13} treme={eu ? m.mal * (m.b > 30 ? 0.3 : 1) : 0} /><Rotulo x={XA[k]} y={CHAO - 178} texto={d.n} tam={13} claro cor={d.c === "#0ea5e9" ? "#0369a1" : d.c === "#8b5cf6" ? "#6d28d9" : "#15803d"} /><Rotulo x={XA[k]} y={CHAO - 40} texto={d.v} tam={12} />{d.d ? <text x={XA[k]} y={CHAO + 20} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={11} fill="#4a2a10">{d.d}</text> : null}</g>;
        })}
        {qual >= 0 && m.mal > 0.15 ? <Interroga p={{ x: XA[qual] + 66, y: 112 }} f={f} /> : null}
        {m.ok && m.b > 0 && m.b < 60 ? Array.from({ length: 7 }, (_, k) => { const q = fase(m.b, k * 4, 40 + k * 3); return <circle key={k} cx={XA[Math.max(0, qual)] + Math.sin(k * 2 + q * 4) * 24} cy={130 - q * 90} r={10 + q * 16} fill="#fff" opacity={(1 - q) * 0.6} />; }) : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Égide: a muralha da cidade e o escudo
const Escudo: React.FC<{ f: number; gira?: boolean }> = ({ f, gira }) => <g transform={gira ? `rotate(${f * 24})` : ""} {...L}><circle r={34} fill="#7e22ce" /><circle r={24} fill="#c084fc" strokeWidth={2.6} /><circle r={12} fill={OURO} strokeWidth={2.6} />{[0, 60, 120, 180, 240, 300].map((a) => <path key={a} d="M0,-13 L4,-23 H-4 Z" fill={OURO} strokeWidth={1.8} transform={`rotate(${a})`} />)}<path d="M-24,-16 A29 29 0 0 1 2,-29" stroke="#f3e8ff" strokeWidth={4} fill="none" strokeLinecap="round" /></g>;
const egide: Oficio = {
  placa: "muralha da cidade", ocioso: "A muralha está de pé. Esperando a próxima varredura.",
  heroi: { manto: "#7e22ce", cabelo: "#1d1d2b", estilo: "longo", cabeca: "elmo", tunica: "#e9d5ff" }, mao: ({ f }) => <g transform="translate(8 4)"><Escudo f={f} /></g>, voa: ({ f }) => <Escudo f={f} gira />, volta: true, zoom: 1.4,
  alvo: (p) => ({ x: lado(daApp(p), apps6(p).length, 400, 1170), y: 186 }),
  Fundo: ({ f }) => <g><Ceu id="egi-c" f={f} cores={["#1e1b4b", "#6d28d9", "#f0abfc"]} estrelas={20} /><path d="M-60,330 Q180,170 420,250 T880,200 T1400,260 V420 H-60 Z" fill="#3b1d6b" /></g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, l = apps6(p), i = daApp(p), x = (k: number) => lado(k, l.length, 400, 1170), ev = e && e.desfecho !== "ronda", sbom = /sbom|escaneando/.test(e?.tipo ?? ""), portas = g ? meta(g, "portas_publicas") : null, seg = g ? meta(g, "criticas_segredos") : null;
    return (
      <g>
        <rect x={-100} y={CHAO - 6} width={1600} height={200} fill="#8a7a5c" {...L} />
        {l.map((a, k) => { const b = ilumina(p, x(k)), eu = ev && k === i, selado = eu && sbom && m.b >= 0 && e!.desfecho !== "falhou"; return (
          <g key={k}>
            <Templo x={x(k)} y={CHAO - 52} s={1.08} cor={a ? corDaApp(a) : "#94a3b8"} f={f} />
            {eu && sbom && m.ve > 0 && m.b < 30 ? <g transform={`translate(${x(k)} ${entre(60, 124, m.ve)})`} opacity={(1 - m.pos) * m.ve}><Papiro giro={Math.sin(f / 12) * 5} s={0.95} texto="?" /></g> : null}
            {selado ? <g transform={`translate(${x(k)} 214) scale(${estala(fase(m.b, 0, 14)) * (1 - m.sai)})`} opacity={0.95}><circle r={50 + Math.sin(f / 8) * 3} fill="#c084fc" opacity={0.28} /><circle r={50 + Math.sin(f / 8) * 3} fill="none" stroke="#e9d5ff" strokeWidth={4} /></g> : null}
            {b > 0.2 ? <circle cx={x(k)} cy={206} r={58 * b} fill="none" stroke="#e9d5ff" strokeWidth={5} opacity={b} /> : null}
          </g>); })}
        {/* muralha na frente das casas, com ameias */}
        <g {...L}><rect x={290} y={CHAO - 50} width={1010} height={56} fill="#b9aa8a" />{Array.from({ length: 21 }, (_, k) => <rect key={k} x={290 + k * 49} y={CHAO - 66} width={28} height={20} fill="#cbbd9d" />)}</g>{Array.from({ length: 26 }, (_, k) => <path key={k} d={`M${300 + k * 40},${CHAO - 42 + (k % 2) * 22} h24`} stroke="#8f8163" strokeWidth={3} />)}
        {l.map((a, k) => <Rotulo key={k} x={x(k)} y={CHAO - 22} texto={a || "app"} tam={12} />)}
        {/* invasores: porta pública ou vulnerabilidade */}
        {ev && !sbom && m.ve > 0 ? <g opacity={1 - m.sai} transform={`translate(${x(i)} 0)`}><path d={`M0,${CHAO - 50} l-14,20 l16,12 l-10,24`} stroke={LINHA} strokeWidth={7} fill="none" opacity={1 - (m.ok ? m.pos : 0)} />{[0, 1, 2].map((k) => { const q = m.ok ? m.pos : 0; return <g key={k} transform={`translate(${(k - 1) * 60 + (k - 1) * q * 260} ${entre(30, 128 + k * 10, m.ve) - q * 190 + Math.sin(f / 5 + k) * 5}) rotate(${q * 300})`} {...L}><path d="M-20,12 Q-24,-22 0,-24 Q24,-22 20,12 L10,6 L0,14 L-10,6 Z" fill="#7f1d1d" /><path d="M-14,-20 l-8,-14 l14,6 M14,-20 l8,-14 l-14,6" fill="#450a0a" /><circle cx={-7} cy={-6} r={4} fill="#fde047" strokeWidth={1.6} /><circle cx={7} cy={-6} r={4} fill="#fde047" strokeWidth={1.6} /></g>; })}</g> : null}
        {portas !== null && seg !== null ? <Rotulo x={1090} y={66} texto={`${portas} portas abertas, ${seg} brechas`} tam={12} cor={portas + seg ? "#b91c1c" : "#15803d"} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Nêmesis: a balança dos acessos
const Mascara: React.FC<{ x: number; y: number; giro?: number; cor?: string }> = ({ x, y, giro = 0, cor = "#e11d48" }) => <g transform={`translate(${x} ${y}) rotate(${giro})`} {...L} strokeWidth={2.6}><path d="M-14,-14 Q0,-20 14,-14 Q16,8 0,17 Q-16,8 -14,-14 Z" fill={cor} /><path d="M-9,-5 l7,2 l-7,3 Z M9,-5 l-7,2 l7,3 Z" fill={LINHA} stroke="none" /><path d="M-6,9 Q0,4 6,9" fill="none" strokeWidth={2.2} /></g>;
const nemesis: Oficio = {
  placa: "juíza dos acessos", ocioso: "O tribunal está vazio. Esperando a próxima auditoria.",
  heroi: { manto: "#be185d", cabelo: "#1d1d2b", estilo: "longo", cabeca: "louro", tunica: "#fce7f3" },
  mao: () => <g {...L} transform="rotate(12)"><polygon points="-6,-8 6,-8 5,-84 0,-96 -5,-84" fill="#e2e8f0" /><line x1={0} y1={-14} x2={0} y2={-80} stroke="#94a3b8" strokeWidth={2.4} /><rect x={-17} y={-12} width={34} height={8} rx={3} fill={OURO} /><rect x={-4} y={-5} width={8} height={20} fill="#7a4a20" /></g>,
  voa: () => <g><path d="M-30,44 Q46,0 -30,-44 Q10,0 -30,44 Z" fill="#fff" stroke="#f9a8d4" strokeWidth={5} /></g>, alvo: () => ({ x: 960, y: 196 }), zoom: 1.22,
  Fundo: ({ f }) => <g><rect x={-300} y={-200} width={1900} height={800} fill="#4a1238" />{Array.from({ length: 9 }, (_, k) => <g key={k} opacity={0.75}><Coluna x={k * 170 - 20} y={340} h={330} w={54} cor="#8c4a72" /></g>)}<polygon points="560,-60 980,-60 1180,420 360,420" fill="#fbcfe8" opacity={0.1 + 0.02 * Math.sin(f / 20)} /></g>,
  Mundo: (p) => {
    const { f, m, e, g, bruto } = p, neg = g ? meta(g, "acessos_negados") : null, s = obj(obj(bruto).saude), okN = num(s.ok_24h), ev = e && e.desfecho !== "ronda", peso = ev ? m.mal : 0, base = neg === null ? 0 : neg > 10 ? 6 : -6, ang = base + peso * 11 + Math.sin(f / 22) * 1.4 - (ev && m.b > 0 ? Math.sin(m.b / 3) * 7 * Math.exp(-m.b / 18) : 0), r = (ang * Math.PI) / 180, C: Pt = { x: 770, y: 112 }, R = 190;
    const prato = (d: number) => ({ x: C.x + Math.cos(r) * R * d, y: C.y + Math.sin(r) * R * d + 96 }), E = prato(-1), D = prato(1), q = m.ok ? m.pos : 0, n = Math.min(14, Math.max(neg ? 4 : 0, Math.round(v0(neg, 0) / 9)));
    return (
      <g>
        <rect x={-100} y={CHAO - 8} width={1600} height={200} fill="#d9b8c9" {...L} />{Array.from({ length: 18 }, (_, k) => <line key={k} x1={k * 84} y1={CHAO - 6} x2={k * 84 + (k - 9) * 14} y2={CHAO + 60} stroke="#a8788f" strokeWidth={3} />)}
        <g {...L}><path d={`M710,${CHAO} h120 l-16,-22 h-88 Z`} fill={OURO} /><rect x={761} y={100} width={18} height={182} fill={OURO} /><line x1={C.x - Math.cos(r) * R} y1={C.y - Math.sin(r) * R} x2={C.x + Math.cos(r) * R} y2={C.y + Math.sin(r) * R} stroke={LINHA} strokeWidth={17} strokeLinecap="round" /><line x1={C.x - Math.cos(r) * R} y1={C.y - Math.sin(r) * R} x2={C.x + Math.cos(r) * R} y2={C.y + Math.sin(r) * R} stroke={OURO} strokeWidth={10} strokeLinecap="round" /><circle cx={C.x} cy={C.y} r={17} fill="#be185d" /></g>
        {[E, D].map((P, k) => <g key={k} {...L} strokeWidth={3}><path d={`M${P.x},${P.y - 96} L${P.x - 62},${P.y} M${P.x},${P.y - 96} L${P.x + 62},${P.y}`} fill="none" stroke="#7a5a12" /><path d={`M${P.x - 76},${P.y} H${P.x + 76} Q${P.x + 50},${P.y + 34} ${P.x},${P.y + 34} Q${P.x - 50},${P.y + 34} ${P.x - 76},${P.y} Z`} fill={OURO} /></g>)}
        {/* aceitos: louros; negados: máscaras empilhadas */}
        {Array.from({ length: 6 }, (_, k) => <g key={k} transform={`translate(${E.x - 45 + (k % 4) * 30} ${E.y - 12 - Math.floor(k / 4) * 24})`}><circle r={11} fill="#22c55e" {...L} strokeWidth={2.6} /><path d="M-5,0 l4,4 l6,-8" stroke="#fff" strokeWidth={3} fill="none" /></g>)}
        {Array.from({ length: n }, (_, k) => { const lin = Math.floor(k / 5), novo = ev && k >= n - 5, cai = novo ? 1 - m.ve : 0, fx = q * (60 + semente(k) * 260) * (k % 2 ? 1 : -0.6); return <g key={k} opacity={1 - q}><Mascara x={D.x - 52 + (k % 5) * 26 + (lin % 2) * 8 + fx} y={D.y - 14 - lin * 25 - cai * (240 + k * 20) - q * 140} giro={(semente(k) - 0.5) * 40 + q * 360} cor={["#e11d48", "#9f1239", "#be185d"][k % 3]} /></g>; })}
        <Rotulo x={E.x} y={E.y + 52} texto={okN === null ? "aceitos" : `${okN.toLocaleString("pt-BR")} aceitos`} tam={13} cor="#15803d" />{neg !== null ? <Rotulo x={D.x} y={Math.min(286, D.y + 52)} texto={`${Math.round(neg)} negados em 24 h`} tam={13} cor="#b91c1c" /> : null}
        {p.m.varre > 0 ? <circle cx={entre(E.x, D.x, p.m.varre)} cy={186} r={46} fill="none" stroke="#fff" strokeWidth={5} opacity={0.7} /> : null}
      </g>
    );
  },
};

export const OFICIOS_A: Record<string, Oficio> = { cerbero, atlas, hermes, hestia, egide, nemesis };
export { SEV, apps6, daApp, ilumina, lado, sevDe, v0, CHAO, arr, str };
