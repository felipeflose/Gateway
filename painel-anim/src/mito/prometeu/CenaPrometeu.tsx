import React, { useRef } from "react";
import { useCurrentFrame } from "remotion";
import { Louro, LINHA, OURO, PX, SANS } from "../Palco";
import { SEV } from "../dados";
import type { Guardiao } from "../dados";
import { camera, enquadra, entre, estala, fase, Foco, freia, Legenda, naTela, suave, tremor, type Pt, type Tomada } from "../cinema";
import { Aguia, corDe, DE_PE, Etiqueta, Fogo, Gladiador, Golem, Prometeu, type AtuacaoTita, type EstadoGolem, type Luta } from "./Lutadores";
import { pct, segundos, veredito, type Arena, type Lutador, type Prova } from "./dados";

// O coliseu do Prometeu. Cada prova do Arsenal é uma luta: ele acende a pira da prova com o fogo roubado, dois modelos
// reais entram e cada um enfrenta o golem da prova. O golem racha pelo acerto medido e a luta dura a latência medida
// (o mais rápido termina antes). Quem venceu sobe no pódio. Com a arena rodando, mostra a luta que está acontecendo.

export type PropsPrometeu = { g: Guardiao | null; arena: Arena; /** quadro da arena, quando ela reveza com o arsenal */ quadro?: number };

export const T = { lanca: 34, acende: 62, entra: 74, chega: 140, luta: 156, rapido: 276, lento: 334, veredito: 352, podio: 372, recuo: 500, fim: 540 };
const RUNA: Record<string, string> = { triagem_json: "{ }", codigo_patch: "</>", sdd_spec: "SPEC", sql_dados: "SQL", devsecops: "SEC", juiz_kpi: "KPI" };
const GERAL = { x: 770, y: 165, z: 1 };
const CHAO = 302, MURO = 148;
const posPira = (k: number, n: number): Pt => ({ x: n <= 1 ? 770 : 384 + (k * 800) / (n - 1), y: MURO });
const LADOS = [{ porta: 300, luta: 486, golem: 608, dir: 1 }, { porta: 1300, luta: 1054, golem: 932, dir: -1 }];
const semente = (k: number) => { const s = Math.sin(k * 91.7) * 43758.5; return s - Math.floor(s); };
const pt = (a: Pt, b: Pt, k: number): Pt => ({ x: entre(a.x, b.x, k), y: entre(a.y, b.y, k) });
const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);
const tamanho = (gb: number | null) => 0.58 + Math.min(1, (gb ?? 4) / 9) * 0.32;

// ---------------------------------------------------------------- cenário
const Ceu: React.FC<{ f: number }> = ({ f }) => (
  <g>
    <defs><linearGradient id="pro-ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3b1d5a" /><stop offset="0.5" stopColor="#c2410c" /><stop offset="1" stopColor="#fdba74" /></linearGradient></defs>
    <rect x={-300} y={-260} width={1900} height={560} fill="url(#pro-ceu)" />
    <circle cx={900} cy={30} r={46} fill="#fde68a" /><circle cx={900} cy={30} r={66 + Math.sin(f / 30) * 3} fill="#fde68a" opacity={0.2} />
    {[0, 1, 2].map((k) => <g key={k} transform={`translate(${((k * 520 + f * (0.2 + k * 0.1)) % 1700) - 200} ${-6 + k * 17})`} fill="#7c2d5a" opacity={0.55}><ellipse rx={90} ry={9} /><ellipse cx={34} cy={-7} rx={48} ry={9} /></g>)}
  </g>
);

const TONS = ["#f1c9a0", "#c98f62", "#8d5a3a", "#e8b48a"], ROUPAS = ["#e2e8f0", "#fca5a5", "#93c5fd", "#fde68a", "#86efac", "#d8b4fe"];
/** Um bloco da plateia; desenhado uma vez, e só o bloco pula. */
const Torcida: React.FC<{ s: number; bracos: boolean }> = React.memo(({ s, bracos }) => (
  <g>{Array.from({ length: 8 }, (_, k) => {
    const x = k * 21 + semente(s * 9 + k) * 6, pele = TONS[Math.floor(semente(s + k * 3) * 4)], y = semente(s * 5 + k) * 4;
    return (
      <g key={k} transform={`translate(${x} ${y})`}>
        {bracos ? <path d="M-6,4 L-10,-13 M6,4 L10,-13" stroke={pele} strokeWidth={3.6} strokeLinecap="round" /> : null}
        <path d="M-9,16 Q-9,1 0,1 Q9,1 9,16 Z" fill={ROUPAS[Math.floor(semente(s * 7 + k) * 6)]} stroke={LINHA} strokeWidth={1.3} /><circle cy={-4} r={6} fill={pele} stroke={LINHA} strokeWidth={1.3} />
      </g>);
  })}</g>
));
const Arquibancada: React.FC<{ f: number; festa: number }> = ({ f, festa }) => (
  <g>
    {[0, 1, 2].map((l) => (
      <g key={l}>
        <rect x={-120} y={50 + l * 31} width={1560} height={40} fill={["#a16f45", "#b98252", "#cf9660"][l]} stroke={LINHA} strokeWidth={2} />
        {Array.from({ length: 9 }, (_, b) => (
          <g key={b} transform={`translate(${-100 + b * 170 + (l % 2) * 30} ${62 + l * 31 - Math.abs(Math.sin(f / (festa > 0.4 ? 4 : 17) + b * 1.1 + l * 2)) * entre(1.5, 10, festa)})`}><Torcida s={l * 20 + b} bracos={festa > 0.4} /></g>
        ))}
      </g>
    ))}
  </g>
);

const Muro: React.FC = React.memo(() => (
  <g>
    <rect x={-120} y={MURO} width={1560} height={66} fill="#d9a56c" stroke={LINHA} strokeWidth={3.5} /><rect x={-120} y={MURO} width={1560} height={9} fill="#f0c792" stroke={LINHA} strokeWidth={2} />
    {Array.from({ length: 40 }, (_, k) => <path key={k} d={`M${-110 + k * 39},${MURO + 10 + (k % 2) * 28} v26`} stroke="#b07b45" strokeWidth={2} />)}<path d={`M-120,${MURO + 37} H1440`} stroke="#b07b45" strokeWidth={2} />
    <rect x={-120} y={MURO + 66} width={1560} height={240} fill="#ecc98f" /><rect x={-120} y={MURO + 66} width={1560} height={10} fill="#b98a50" />
    {Array.from({ length: 70 }, (_, k) => <ellipse key={k} cx={280 + semente(k) * 1020} cy={MURO + 86 + semente(k + 40) * 92} rx={5 + semente(k + 9) * 12} ry={1.6} fill={k % 3 ? "#d9b074" : "#f7dfb0"} />)}
    {[318, 1250].map((x) => <g key={x}><path d={`M${x - 40},${MURO + 72} V${MURO + 22} Q${x},${MURO - 14} ${x + 40},${MURO + 22} V${MURO + 72} Z`} fill="#1c1017" stroke={LINHA} strokeWidth={4} /><path d={`M${x - 32},${MURO + 18} h64 M${x - 22},${MURO + 4} v30 M${x},${MURO - 2} v34 M${x + 22},${MURO + 4} v30`} stroke="#64748b" strokeWidth={4} /></g>)}
  </g>
));

/** Pira da prova, com o estandarte de quem manda nela. */
const Pira: React.FC<{ p: Prova; q: Pt; f: number; fogo: number; k: number; foco: boolean }> = ({ p, q, f, fogo, k, foco }) => {
  const nome = p.titular?.modelo ?? p.campeao?.modelo ?? "sem campeão", cor = p.campeao ? corDe(nome) : "#57534e", on = Math.sin(f / 18 + k) * 2;
  return (
    <g transform={`translate(${q.x} ${q.y})`}>
      {fogo > 0.02 ? <g transform="translate(0 -16)"><circle cy={-16} r={40} fill="#fbbf24" opacity={0.16 * fogo} /><Fogo f={f} s={0.72 * fogo} semente={k * 2} /></g>
        : <path d={`M0,-18 q${6 + on},-10 0,-20 q-6,-10 2,-20`} stroke="#e7e5e4" strokeWidth={3} fill="none" opacity={0.4} />}
      <path d="M-22,-19 h44 l-9,17 h-26 Z" fill="#8f5520" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" /><rect x={-8} y={-3} width={16} height={7} fill="#8f5520" stroke={LINHA} strokeWidth={2.5} />
      <path d={`M-60,8 H60 L${60 + on},46 L${on},57 L${-60 + on},46 Z`} fill={cor} stroke={foco ? OURO : LINHA} strokeWidth={foco ? 4 : 2.5} strokeLinejoin="round" />
      <text x={on * 0.4} y={23} textAnchor="middle" fontFamily={PX} fontSize={10} fill="#fff">{RUNA[p.id] ?? "?"}</text>
      <text x={on * 0.7} y={39} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={10.5} fill="#fff">{curto(nome, 19)}</text>
    </g>
  );
};

// ---------------------------------------------------------------- a luta em números
/** Quando cada um termina: proporcional à latência medida, com o mais rápido em T.rapido. */
export function fimDaLuta(ls: Lutador[]): number[] {
  const menor = Math.min(...ls.map((l) => Math.max(0.1, l.seg)));
  return ls.map((l) => Math.min(T.lento, T.luta + (T.rapido - T.luta) * (Math.max(0.1, l.seg) / menor)));
}
const batidas = (fim: number) => [1, 2, 3].map((k) => T.luta + ((fim - T.luta) * k) / 3);
/** Movimento da arma e o avanço do corpo em volta das batidas. */
function golpear(t: number, hits: number[], arco: boolean): { ang: number; avanca: number; puxa: number } {
  for (const h of hits) {
    const d = t - h;
    if (d < -18 || d > 14) continue;
    if (arco) return { ang: 0, avanca: d >= 0 ? -(1 - fase(d, 0, 10)) * 5 : 0, puxa: d < -5 ? suave(fase(d, -18, -7)) : 0 };
    if (d < -5) { const k = suave(fase(d, -18, -6)); return { ang: entre(18, -118, k), avanca: -k * 12, puxa: 0 }; }
    if (d < 0) { const k = fase(d, -5, 0); return { ang: entre(-118, 70, k * k), avanca: entre(-12, 30, k), puxa: 0 }; }
    const k = suave(fase(d, 2, 14)); return { ang: entre(70, 18, k), avanca: 30 * (1 - k), puxa: 0 };
  }
  return { ang: arco ? 0 : 18, avanca: 0, puxa: 0 };
}
const ultimo = (t: number, hits: number[]) => { const h = hits.filter((x) => t >= x).pop(); return h === undefined ? -1 : t - h; };

const Faisca: React.FC<{ p: Pt; t: number; boa: boolean }> = ({ p, t, boa }) => t < 0 || t > 11 ? null : (
  <g transform={`translate(${p.x} ${p.y})`} opacity={1 - t / 12}>
    <circle r={8 + t * 3.4} fill="none" stroke="#fff" strokeWidth={5 - t * 0.4} />
    {Array.from({ length: 9 }, (_, k) => { const a = k * 0.7 + 0.2, d = 12 + freia(t / 11) * 40; return <line key={k} x1={Math.cos(a) * d * 0.5} y1={Math.sin(a) * d * 0.5} x2={Math.cos(a) * d} y2={Math.sin(a) * d} stroke={boa ? "#fde047" : "#cbd5e1"} strokeWidth={4} strokeLinecap="round" />; })}
  </g>
);

/** Faixa de um lutador no alto da tela; a barra é o que resta do golem dele. */
const Placar: React.FC<{ l: Lutador; meta: number | null; t: number; fim: number; direita: boolean }> = ({ l, meta, t, fim, direita }) => {
  const feitas = batidas(fim).reduce((s, h) => s + fase(t, h, h + 6), 0) / 3, resta = 1 - (l.nota / 100) * feitas, w = 474;
  const acabou = t >= fim, dentro = l.nota > 0 && (meta === null || l.seg <= meta), cor = corDe(l.modelo), B = 330;
  return (
    <g transform={`translate(${direita ? 786 : 256} 10)`}>
      <rect width={w} height={48} rx={7} fill="#0b0d14" opacity={0.88} stroke={LINHA} strokeWidth={3} /><rect x={direita ? w - 7 : 0} width={7} height={48} rx={3} fill={cor} />
      <text x={18} y={19} fontFamily={SANS} fontWeight={800} fontSize={15} fill="#fff">{curto(l.modelo, 24)}</text>
      <text x={18 + B} y={18} textAnchor="end" fontFamily={SANS} fontSize={12} fill="#fdba74">{l.armaNome}</text>
      <rect x={18} y={27} width={B} height={12} rx={3} fill="#450a0a" stroke="#fff" strokeWidth={1.5} /><rect x={19} y={28} width={Math.max(0, (B - 2) * resta)} height={10} rx={2} fill={resta > 0.5 ? "#22c55e" : "#f59e0b"} />
      <text x={w - 18} y={32} textAnchor="end" fontFamily={PX} fontSize={14} fill={!acabou ? "#fff" : dentro ? "#4ade80" : "#f87171"}>{segundos(l.seg * fase(t, T.luta, fim))}</text>
    </g>
  );
};

const fala = (f: number) => 0.25 + 0.75 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1));
const PEITO: Pt = { x: 96, y: -196 }, QUADRIL: Pt = { x: -70, y: -92 };
function atuar(t: number, f: number, p: Prova | null, bica: number): AtuacaoTita {
  const base: AtuacaoTita = { mao: { x: PEITO.x, y: PEITO.y + Math.sin(f / 14) * 4 }, maoE: QUADRIL, testa: 0, boca: 0, inclina: 0, olhar: 1, chama: 1 };
  if (!p) return bica > 0.3 ? { ...base, testa: 1, boca: 0.7, inclina: 6, olhar: -1, maoE: { x: -20, y: -118 } } : { ...base, boca: t < 110 ? fala(f) : 0, mao: pt(PEITO, { x: 112, y: -222 }, suave(fase(t, 8, 30))) };
  if (t < T.lanca - 6) { const k = suave(fase(t, 6, T.lanca - 8)); return { ...base, mao: pt(PEITO, { x: 10, y: -262 }, k), inclina: -9 * k, testa: -0.8 * k, boca: 0.3 * k }; }
  if (t < T.acende) { const k = freia(fase(t, T.lanca - 6, T.lanca + 4)); return { ...base, mao: pt({ x: 10, y: -262 }, { x: 152, y: -188 }, k), inclina: entre(-9, 12, k), testa: -1, boca: 1 - fase(t, T.lanca + 4, T.acende), chama: t < T.lanca ? 1 : 0 }; }
  const chama = fase(t, T.acende + 10, T.acende + 30);
  if (t < T.luta) return { ...base, chama, maoE: pt(QUADRIL, { x: -96, y: -226 }, suave(fase(t, T.entra, T.entra + 24))), boca: fala(f), testa: 0.3 };
  if (t < T.veredito) { const tenso = fase(t, T.luta, T.lento); return { ...base, inclina: tenso * 7 + Math.sin(f / 5) * tenso, testa: -0.6, olhar: 1, maoE: { x: -62 + Math.sin(f / 3) * 2 * tenso, y: -100 } }; }
  const k = suave(fase(t, T.veredito, T.veredito + 18)) * (1 - suave(fase(t, T.recuo, T.fim)));
  return p.campeao ? { ...base, mao: pt(PEITO, { x: 78, y: -268 + Math.sin(f / 5) * 7 }, k), maoE: pt(QUADRIL, { x: -88, y: -252 + Math.sin(f / 5 + 1) * 7 }, k), feliz: true, boca: t < T.veredito + 60 ? fala(f) : 0, testa: 0.6 }
    : { ...base, maoE: pt(QUADRIL, { x: -30, y: -196 }, k), testa: 0.8, inclina: -3 * k };
}

// ---------------------------------------------------------------- a cena
export const CenaPrometeu: React.FC<PropsPrometeu> = ({ g, arena: nova, quadro }) => {
  const agora = useCurrentFrame(), f = quadro ?? agora;
  const dorme = g !== null && (g.pausado || !g.ativo);
  // o dado novo só entra na virada de uma luta
  const volta = Math.floor(f / T.fim), t = f % T.fim;
  const preso = useRef<{ volta: number; arena: Arena }>({ volta: -1, arena: nova });
  if (preso.current.volta !== volta || preso.current.arena.provas.length === 0 || (nova.aoVivo === null) !== (preso.current.arena.aoVivo === null)) preso.current = { volta, arena: nova };
  const { provas, medidos, grandes } = preso.current.arena;
  const vivo = dorme ? null : nova.aoVivo;
  const n = provas.length, i = dorme || vivo || n === 0 ? -1 : (volta % (n + 1)) - 1;
  const p = i >= 0 ? provas[i] : null, intervalo = !p && !vivo && !dorme && n > 0;

  // quem luta em cada lado (o campeão troca de lado a cada prova, para o fim não ser previsível)
  const troca = i % 2 === 1 && (p?.lutadores.length ?? 0) > 1;
  const times = p ? (troca ? [...p.lutadores].reverse() : p.lutadores) : [];
  const fins = times.length ? fimDaLuta(times) : [], iCamp = p?.campeao ? times.findIndex((l) => l.modelo === p.campeao!.modelo) : -1;
  const vencedor = iCamp >= 0 ? times[iCamp] : null;
  const batidasDe = fins.map(batidas), fimUltimo = fins.length ? Math.max(...fins) : T.lento;
  const alvo = i >= 0 ? posPira(i, n) : { x: 770, y: MURO };

  // câmera: geral, pira da prova, abre na luta, fecha no golpe final, sobe com o campeão e recua
  const xCamp = 770, festaCena = p?.campeao ? fase(t, T.veredito, T.podio) * (1 - fase(t, T.recuo + 10, T.fim)) : 0;
  // todos acertaram: fecha no último golem a cair; alguém falhou: abre e mostra quem foi ao chão
  const falhou = times.findIndex((l) => l.nota < 100);
  const desfecho = falhou >= 0 ? { x: falhou === 1 ? 862 : 650, y: 214, z: 1.14 } : { x: entre(770, times.length ? LADOS[fins.indexOf(fimUltimo)].golem : 770, 0.6), y: 214, z: 1.5 };
  const tomadas: Tomada[] = p ? [
    { t: 0, ...GERAL }, { t: T.lanca, ...GERAL }, { t: T.acende, x: entre(770, alvo.x, 0.8), y: MURO + 12, z: 1.9 }, { t: T.entra + 8, x: entre(770, alvo.x, 0.8), y: MURO + 12, z: 1.95 },
    { t: T.chega, x: 770, y: 206, z: 1.24 }, { t: fimUltimo - 12, x: 770, y: 210, z: 1.32 },
    ...(times.length ? [{ t: fimUltimo + 6, ...desfecho }, { t: T.veredito + 4, ...desfecho }] : [{ t: T.veredito + 4, x: 770, y: 218, z: 1.6 }]),
    { t: T.podio + 26, x: xCamp, y: 184, z: 1.26 }, { t: T.recuo - 10, x: xCamp, y: 182, z: 1.32 }, { t: T.fim - 8, ...GERAL }, { t: T.fim, ...GERAL },
  ] : intervalo ? [{ t: 0, ...GERAL }, { t: 190, ...GERAL }, { t: 250, x: 900, y: 150, z: 1.45 }, { t: T.recuo - 10, x: 910, y: 150, z: 1.5 }, { t: T.fim - 8, ...GERAL }]
    : vivo ? [{ t: 0, x: 770, y: 210, z: 1.45 }, { t: T.fim / 2, x: 770, y: 214, z: 1.6 }, { t: T.fim, x: 770, y: 210, z: 1.45 }] : [{ t: 0, ...GERAL }];
  const cam = camera(t, tomadas), perto = Math.min(1, Math.max(0, (cam.z - 1) / 0.9));

  // impactos: cada batida treme um pouco; o golem caindo treme muito; pódio também; o gigante no portão
  const tremores: Pt[] = p ? [...batidasDe.flatMap((hs, k) => hs.map((h, j) => tremor(t, h, j === 2 ? (times[k].nota === 100 ? 12 : 8) : 3.5, j === 2 ? 18 : 8))), tremor(t, T.acende, 4, 8), p.campeao ? tremor(t, T.podio + 14, 5, 10) : { x: 0, y: 0 }]
    : intervalo ? [250, 300, 350].map((q) => tremor(t, q, 9, 14)) : vivo ? [tremor(f % 70, 40, 5, 9)] : [];
  const tr = tremores.reduce((s, q) => ({ x: s.x + q.x, y: s.y + q.y }), { x: 0, y: 0 });
  const susto = Math.min(1, Math.hypot(tr.x, tr.y) / 5);
  const bica = intervalo ? Math.max(0, Math.sin(Math.PI * fase(t, 120, 136)), Math.sin(Math.PI * fase(t, 142, 158))) : 0;

  // ---- gladiadores
  const lutador = (l: Lutador, k: number) => {
    const L = LADOS[k], hs = batidasDe[k], s = tamanho(l.gb), camp = k === iCamp, caiu = l.nota < 100 && t > fins[k] + 6;
    const vai = fase(t, T.entra, T.chega), g0 = golpear(t, hs, l.arma === "arco");
    let x = entre(L.porta, L.luta, vai), y = CHAO, luta: Luta = { ...DE_PE, ang: g0.ang, puxa: g0.puxa, passo: vai > 0 && vai < 1 ? t / 3.2 : 0 };
    x += L.dir * g0.avanca;
    let vira = L.dir;
    if (caiu) {                                             // o golem que ficou de pé devolve o golpe
      const q = fase(t, fins[k] + 6, fins[k] + 26), longe = entre(34, 14, l.nota / 100), levanta = camp ? suave(fase(t, T.veredito, T.veredito + 12)) : 0;
      x -= L.dir * longe * freia(q); y -= Math.sin(Math.PI * q) * 50; luta = { ...luta, queda: Math.min(1, q * 1.3) * (1 - levanta) };
    }
    if (camp && t > T.veredito) {                           // o campeão corre para o centro e sobe com o pódio
      const de = x, q = fase(t, T.veredito, T.podio + 6), sobe = estala(fase(t, T.podio + 8, T.podio + 24));
      x = entre(de, xCamp, suave(q)); y = CHAO + 6 - sobe * 46; luta = { ...luta, passo: q < 1 ? t / 2.6 : 0, festa: fase(t, T.podio + 20, T.podio + 34) * (1 - fase(t, T.fim - 24, T.fim - 8)), queda: luta.queda * (1 - q) };
    } else if (!camp && t > T.recuo) { x -= L.dir * suave(fase(t, T.recuo, T.fim)) * 260; luta = { ...luta, passo: caiu ? 0 : t / 3.2 }; vira = caiu ? L.dir : -L.dir; }
    if (t < T.entra) return null;
    if (camp && t > T.fim - 24) y += fase(t, T.fim - 24, T.fim - 2) * 160;   // desce pelo alçapão com o pódio
    return (
      <g key={l.modelo}>
        <ellipse cx={x} cy={CHAO + 2} rx={40 * s} ry={6} fill="#000" opacity={camp && t > T.podio ? 0 : 0.26} />
        {vai > 0 && vai < 1 ? [0, 1, 2].map((j) => { const q = ((t + j * 5) % 15) / 15; return <circle key={j} cx={x - L.dir * (18 + q * 30)} cy={CHAO - 3 - q * 9} r={7 * (1 - q)} fill="#f7e3b8" opacity={0.8} />; }) : null}
        <g transform={`translate(${x} ${y}) scale(${vira * s} ${s})`}><Gladiador f={f + k * 31} arma={l.arma} cor={corDe(l.modelo)} l={luta} /></g>
        {l.arma === "arco" ? hs.map((h) => { const q = fase(t, h - 5, h); return q > 0 && q < 1 ? <path key={h} d={`M${entre(L.luta, L.golem, q)},${CHAO - 96 * s} h${-L.dir * 34}`} stroke={LINHA} strokeWidth={4} /> : null; }) : null}
      </g>
    );
  };
  const golem = (l: Lutador, k: number) => {
    const L = LADOS[k], hs = batidasDe[k], feitas = hs.filter((h) => t >= h).length, zerado = l.nota >= 100, fim = fins[k];
    const nasce = estala(fase(t, T.entra + 10, T.chega - 10)), some = fase(t, T.recuo, T.fim - 14);
    const e: EstadoGolem = {
      dano: (l.nota / 100) * (feitas / 3), partiu: zerado && t >= fim ? t - fim : -1, golpe: ultimo(t, hs),
      soco: zerado ? 0 : Math.sin(Math.PI * fase(t, fim + 1, fim + 16)), vence: zerado ? 0 : fase(t, fim + 20, fim + 32) * (1 - fase(t, T.recuo - 40, T.recuo)),
    };
    if (t < T.entra + 10 || some >= 1) return null;
    return (
      <g key={"g" + l.modelo}>
        <clipPath id={`pro-g${k}`}><rect x={-200} y={-100} width={1900} height={CHAO + 8 + 100} /></clipPath>
        <g clipPath={`url(#pro-g${k})`}><g transform={`translate(${L.golem} ${CHAO + (1 - nasce) * 180 + some * 190})`}><Golem f={f + k * 17} runa={RUNA[p!.id] ?? "?"} lado={-L.dir} e={e} /></g></g>
        {nasce < 1 || some > 0 ? <g fill="#d3a868">{[-60, -30, 0, 30, 60].map((d, j) => <ellipse key={d} cx={L.golem + d} cy={CHAO + 3} rx={20} ry={7 + Math.abs(Math.sin(f / 2 + j)) * 5} />)}</g> : null}
        {t > fim && t < T.recuo ? <g transform={`translate(${L.golem} ${zerado ? 250 - freia(fase(t, fim, fim + 24)) * 36 : 264})`} opacity={1 - fase(t, T.recuo - 12, T.recuo)}>
          <g transform={`scale(${estala(fase(t, fim, fim + 12))})`}><text textAnchor="middle" fontFamily={PX} fontSize={19} fill={l.nota >= 100 ? "#4ade80" : l.nota > 0 ? "#fbbf24" : "#f87171"} stroke={LINHA} strokeWidth={5} paintOrder="stroke">{pct(l.nota)}</text></g></g> : null}
        {hs.map((h, j) => <Faisca key={j} p={{ x: L.golem - L.dir * 50, y: CHAO - 82 }} t={t - h} boa={l.nota > 0} />)}
      </g>
    );
  };

  // ---- pódio do campeão
  const podio = vencedor && t > T.podio && t < T.fim ? (() => {
    const k = estala(fase(t, T.podio + 8, T.podio + 24)) - fase(t, T.fim - 24, T.fim - 2) * 1.2, louro = fase(t, T.podio + 26, T.podio + 48), s = tamanho(vencedor.gb);
    return (
      <g>
        <clipPath id="pro-pod"><rect x={600} y={-200} width={340} height={CHAO + 214} /></clipPath>
        <g clipPath="url(#pro-pod)"><g transform={`translate(${xCamp} ${CHAO + 12 - k * 52})`}>
          <rect x={-62} y={0} width={124} height={60} fill="#efe6d6" stroke={LINHA} strokeWidth={3.5} /><rect x={-68} y={-2} width={136} height={11} fill="#fff8ea" stroke={LINHA} strokeWidth={3} />
          <text y={37} textAnchor="middle" fontFamily={PX} fontSize={20} fill="#b45309">1</text><Louro x={0} y={30} r={19} />
        </g></g>
        {louro > 0 && t < T.recuo ? <g transform={`translate(${xCamp} ${entre(40, CHAO - 46 - 164 * s, freia(louro))}) rotate(${(1 - louro) * 200})`}><Louro x={0} y={0} r={17} cor="#eab308" /></g> : null}
        {t < T.podio + 34 ? Array.from({ length: 10 }, (_, j) => { const d = freia(fase(t, T.podio + 6, T.podio + 34)); return <circle key={j} cx={xCamp + (j - 4.5) * (14 + d * 12)} cy={CHAO + 6 - semente(j) * 26 * d} r={13 * (1 - d)} fill="#f7e3b8" opacity={0.9} />; }) : null}
      </g>
    );
  })() : null;

  // ---- o gigante que não cabe no portão (modelos grandes demais para este Mac)
  const gigante = intervalo && grandes && t > 200 && t < T.recuo + 6 ? (() => {
    const k = suave(fase(t, 200, 246)) * (1 - suave(fase(t, T.recuo - 34, T.recuo + 6))), empurra = [250, 300, 350].reduce((s, q) => s + Math.sin(Math.PI * fase(t, q - 14, q + 8)), 0);
    const suor = t > 360;
    return (
      <g transform={`translate(${940 - empurra * 4} ${300 - k * 198 + empurra * 12}) rotate(${empurra * 3 * (t > 290 && t < 320 ? -1 : 1)})`}>
        <path d="M-150,180 Q-150,74 -60,66 L60,66 Q150,74 150,180 Z" fill={suor ? "#b45309" : "#a16207"} stroke={LINHA} strokeWidth={5} />
        <path d="M-64,-36 C-90,-120 20,-140 66,-84 L52,-40 Z" fill="#7c3aed" stroke={LINHA} strokeWidth={5} strokeLinejoin="round" />
        <path d="M-40,0 H40 V80 H-40 Z" fill="#1c1017" />
        <path d="M-62,76 L-66,-14 C-62,-76 62,-76 66,-14 L62,76 L18,66 L12,18 L-12,18 L-18,66 Z" fill="#cbd5e1" stroke={LINHA} strokeWidth={5} strokeLinejoin="round" />
        <path d="M-50,-6 L-10,-2 L-12,16 L-46,12 Z M50,-6 L10,-2 L12,16 L46,12 Z" fill="#111827" stroke={LINHA} strokeWidth={3} />
        {[-28, 28].map((x) => <circle key={x} cx={x + Math.sin(f / 16) * 5} cy={6} r={suor ? 6.5 : 5} fill="#fde047" />)}
        {suor ? [0, 1].map((j) => { const q = ((f + j * 16) % 32) / 32; return <path key={j} d="M0,-8 q6,9 0,13 q-6,-4 0,-13 Z" fill="#7dd3fc" stroke={LINHA} strokeWidth={1.5} transform={`translate(${j ? 72 : -72} ${-30 + q * 50})`} opacity={1 - q} />; }) : null}
      </g>
    );
  })() : null;

  // ---- ao vivo: o golem apanha sem placar, porque a nota ainda não existe
  const lutaViva = vivo ? (() => {
    const q = f % 70, h = [40], g0 = golpear(q, h, vivo.lutador.arma === "arco"), s = tamanho(vivo.lutador.gb);
    return (
      <g>
        <g transform={`translate(860 ${CHAO})`}><Golem f={f} runa={RUNA[provas.find((x) => x.nome === vivo.prova)?.id ?? ""] ?? "?"} lado={-1} e={{ dano: 0, partiu: -1, golpe: ultimo(q, h), soco: 0, vence: 0 }} /></g>
        <ellipse cx={738} cy={CHAO + 2} rx={40 * s} ry={6} fill="#000" opacity={0.26} />
        <g transform={`translate(${738 + g0.avanca} ${CHAO}) scale(${s})`}><Gladiador f={f} arma={vivo.lutador.arma} cor={corDe(vivo.lutador.modelo)} l={{ ...DE_PE, ang: g0.ang, puxa: g0.puxa }} /></g>
        <g transform={`translate(700 ${CHAO - 172 * s})`}><Etiqueta nome={vivo.lutador.modelo} arma={vivo.lutador.armaNome} cor={corDe(vivo.lutador.modelo)} /></g>
        <Faisca p={{ x: 810, y: CHAO - 82 }} t={q - 40} boa />
      </g>
    );
  })() : null;

  // ---- bola de fogo, da mão dele até a pira (em coordenadas da tela)
  const bola = p && t >= T.lanca && t < T.acende ? (() => {
    const onde = (q: number): Pt => { const k = fase(q, T.lanca, T.acende), b = naTela(camera(q, tomadas), { x: alvo.x, y: alvo.y - 24 }), r = pt({ x: 306, y: 176 }, b, k); return { x: r.x, y: r.y - Math.sin(Math.PI * k) * 90 }; };
    return <g>{[10, 8, 6, 4, 2].map((d) => { const q = onde(Math.max(T.lanca, t - d)); return <circle key={d} cx={q.x} cy={q.y} r={17 - d} fill={d > 5 ? "#dc2626" : "#f97316"} opacity={0.75 - d * 0.05} />; })}<circle cx={onde(t).x} cy={onde(t).y} r={17} fill="#fbbf24" stroke={LINHA} strokeWidth={2.5} /><circle cx={onde(t).x} cy={onde(t).y} r={9} fill="#fef9c3" /></g>;
  })() : null;

  // ---- legenda
  const comCampeao = provas.filter((q) => q.campeao).length;
  let quem = "PROMETEU", cor = "#dc2626", texto = "", tl = t;
  if (dorme) texto = "A arena está fechada: Prometeu está de folga. Use Retomar na aba para reabrir.";
  else if (vivo) { quem = "AO VIVO"; texto = `${vivo.lutador.modelo} enfrenta agora a prova ${vivo.prova}.${vivo.total ? ` Lutas prontas: ${vivo.feitas} de ${vivo.total}.` : ""}`; tl = 400; }
  else if (n === 0) texto = "Os portões ainda não abriram. Esperando as provas da arena.";
  else if (!p) {
    if (t < 200 || !grandes) texto = `${medidos ? `${medidos} modelos já foram medidos. ` : ""}${comCampeao} de ${n} provas têm campeão. ${comCampeao < n ? "Quem vai roubar a próxima coroa?" : "O fogo está aceso em todas as piras."}`;
    else { quem = "O PORTEIRO"; cor = "#7c3aed"; texto = `${grandes} modelos são grandes demais para este Mac e ficaram do lado de fora.`; tl = t - 200; }
  } else if (t < T.luta) { quem = `PROVA ${i + 1} DE ${n}`; cor = "#b45309"; texto = `${p.nome}.${p.meta !== null ? ` Para valer a coroa, derrube o golem em até ${segundos(p.meta)}.` : ""}`; }
  else if (!times.length) { texto = t < T.veredito ? "Ninguém entrou. O golem desta prova continua esperando o primeiro desafiante." : "Esta pira só fica acesa quando um modelo for medido nela."; tl = t - (t < T.veredito ? T.luta : T.veredito); }
  else if (t < T.veredito) { quem = "A LUTA"; cor = "#1d4ed8"; const a = (l: Lutador) => `${l.modelo}${l.armaNome ? `, com ${l.armaNome}` : ""}`; texto = times.length > 1 ? `${a(times[0])}, contra ${a(times[1])}.` : `${a(times[0])}, luta sem rival.`; tl = t - T.luta; }
  else { quem = "CAMPEÃO"; cor = "#15803d"; texto = veredito(p); tl = t - T.veredito; }

  const acesa = (q: Prova, k: number) => k === i ? (q.campeao ? (t >= T.acende ? estala(fase(t, T.acende, T.acende + 14)) * 1.15 : 0) : t >= T.acende ? Math.max(0, 1 - fase(t, T.acende, T.luta)) : 0) : q.campeao && !dorme ? 1 : 0;
  const atuacao: AtuacaoTita = dorme ? { mao: { x: 66, y: -84 }, maoE: QUADRIL, testa: 0, boca: 0, inclina: -5, olhar: 0, chama: 0, dorme: true }
    : vivo ? atuar(T.luta + 90, f, provas[0] ?? null, 0) : atuar(t, f, p, bica);
  const festaTorcida = Math.max(festaCena, vivo ? 0.6 : 0, p && t > T.chega && t < T.veredito ? 0.35 + susto * 0.6 : 0);

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <g transform={`translate(${tr.x} ${tr.y})`}>
        <g transform={enquadra(cam, 0.35)}><Ceu f={f} /></g>
        <g transform={enquadra(cam, 0.82)}><Arquibancada f={f} festa={festaTorcida} /></g>
        <g transform={enquadra(cam)}>
          {gigante}
          <Muro />
          {provas.map((q, k) => <Pira key={q.id} p={q} q={posPira(k, n)} f={f} fogo={acesa(q, k)} k={k} foco={k === i && t > T.acende} />)}
          {times.map(golem)}
          {p && !times.length && t > T.entra ? (() => { const nasce = estala(fase(t, T.entra + 10, T.chega - 10)), some = fase(t, T.recuo, T.fim - 14); return (
            <g><clipPath id="pro-so"><rect x={500} y={-100} width={540} height={CHAO + 108} /></clipPath><g clipPath="url(#pro-so)"><g transform={`translate(770 ${CHAO + (1 - nasce) * 180 + some * 190})`}><Golem f={f} runa={RUNA[p.id] ?? "?"} lado={Math.sin(f / 40) > 0 ? 1 : -1} e={{ dano: 0, partiu: -1, golpe: -1, soco: 0, vence: t < T.luta + 60 ? fase(t, T.luta, T.luta + 14) * (1 - fase(t, T.luta + 44, T.luta + 60)) : 0, dorme: t > T.veredito }} /></g></g>
              {t > T.luta + 50 && t < T.recuo ? <g transform={`translate(${430 + (t - T.luta - 50) * 2.8} ${CHAO - 10 - Math.abs(Math.sin(t / 9)) * 16}) rotate(${t * 7})`}>{[0, 45, 90, 135].map((a) => <ellipse key={a} rx={15} ry={6} fill="none" stroke="#7a4a20" strokeWidth={3} transform={`rotate(${a})`} />)}</g> : null}</g>); })() : null}
          {podio}
          {times.map((l, k) => ({ l, k })).sort((a, b) => Number(a.k === iCamp) - Number(b.k === iCamp)).map(({ l, k }) => lutador(l, k))}
          {lutaViva}
        </g>

        {/* o golpe final clareia a tela por um instante */}
        {p ? fins.map((h, k) => t >= h && t < h + 4 && times[k].nota >= 100 ? <rect key={k} width={1280} height={400} fill="#fff7d6" opacity={0.5 * (1 - (t - h) / 4)} /> : null) : null}
        <Foco id="pro-foco" p={p && t < T.entra ? naTela(cam, alvo) : { x: 770, y: 190 }} raio={entre(980, 640, perto)} forca={dorme ? 0.9 : perto * 0.55} />
        {festaCena > 0 ? Array.from({ length: 46 }, (_, k) => { const x = 280 + semente(k) * 1000, y = ((semente(k + 70) * 420 + t * (1.6 + semente(k + 5) * 1.5)) % 420) - 20; return <rect key={k} x={x + Math.sin(f / 14 + k) * 9} y={y} width={9} height={6} rx={k % 3 ? 3 : 0} fill={["#f43f5e", "#facc15", "#fff", "#fb923c"][k % 4]} opacity={festaCena} transform={`rotate(${f * 4 + k * 40} ${x + 4} ${y + 3})`} />; }) : null}
        {/* brasas no ar */}
        {Array.from({ length: 16 }, (_, k) => { const q = ((f * (0.5 + semente(k) * 0.5) + semente(k + 20) * 340) % 340) / 340; return <circle key={k} cx={semente(k + 3) * 1280 + Math.sin(f / 22 + k) * 14} cy={330 - q * 330} r={1.2 + semente(k + 8) * 1.8} fill="#fdba74" opacity={Math.sin(Math.PI * q) * 0.75} />; })}

        {/* primeiro plano: a tribuna */}
        <clipPath id="pro-trib"><rect x={-40} y={-60} width={700} height={386} /></clipPath>
        <g clipPath="url(#pro-trib)"><g transform={`translate(${-perto * 16} ${perto * 14}) scale(${1 + perto * 0.05})`}>
          <g transform="translate(146 396) scale(1.1)"><Prometeu f={f} a={atuacao} /></g>
          <rect x={-30} y={308} width={318} height={17} fill="#e9d9bd" stroke={LINHA} strokeWidth={4} /><rect x={-30} y={298} width={332} height={15} rx={3} fill="#fff3da" stroke={LINHA} strokeWidth={4} />
          <g transform={`translate(34 ${298 - susto * 5}) scale(0.94)`}><Aguia f={f} susto={susto} bica={bica} /></g>
        </g></g>
        {bola}
      </g>

      {/* placar de jogo de luta: quanto resta do golem e o tempo real medido */}
      {times.length && t > T.entra + 24 && t < T.podio ? <g transform={`translate(0 ${-70 * (1 - estala(fase(t, T.entra + 24, T.entra + 42)) + fase(t, T.veredito, T.podio))})`}>
        {times.map((l, k) => <Placar key={l.modelo} l={l} meta={p!.meta} t={t} fim={fins[k]} direita={k === 1} />)}
        {times.length > 1 ? <g transform="translate(758 34)"><circle r={21} fill="#dc2626" stroke={LINHA} strokeWidth={3.5} /><text y={6} textAnchor="middle" fontFamily={PX} fontSize={13} fill="#fff">VS</text></g> : null}
      </g> : null}
      <Legenda quem={quem} cor={cor} texto={texto} t={tl} />
      <g transform="translate(14 12)">
        <rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} />
        <text x={12} y={17} fontFamily={PX} fontSize={11} fill={LINHA}>PROMETEU</text>
        <text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{g?.nota === null || !g ? "senhor da arena" : `arena · nota ${Math.round(g.nota!)}%`}</text>
        {(g?.slos ?? []).slice(0, 5).map((q, k) => <circle key={q.id} cx={136 + k * 14} cy={25} r={5} fill={SEV[q.sev]} stroke={LINHA} strokeWidth={2} opacity={q.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />)}
      </g>
      {vivo ? <g transform="translate(1150 14)"><rect width={114} height={26} rx={6} fill="#dc2626" stroke={LINHA} strokeWidth={3} /><circle cx={16} cy={13} r={5} fill="#fff" opacity={0.5 + 0.5 * Math.sin(f / 6)} /><text x={66} y={18} textAnchor="middle" fontFamily={PX} fontSize={10} fill="#fff">AO VIVO</text></g> : null}
    </svg>
  );
};
