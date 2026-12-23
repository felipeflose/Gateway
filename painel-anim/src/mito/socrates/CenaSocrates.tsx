import React, { useRef } from "react";
import { useCurrentFrame } from "remotion";
import { Cerbero } from "../../fila/cerbero";
import { Deus } from "../Deus";
import { VISUAL } from "../visual";
import { LINHA, OURO, PX, SANS } from "../Palco";
import { SEV } from "../dados";
import type { Guardiao } from "../dados";
import { Alfinete, Barbante, camera, Selo, enquadra, entre, estala, fase, Foco, fonteDe, freia, Legenda, naTela, quebra, suave, tremor, type Pt, type Tomada } from "../cinema";
import { Detetive, Moscardo, type Atuacao } from "./Detetive";
import { verdadeDe, type Caso, type Desfecho, type Quadro, type Suspeito } from "./dados";

// Sócrates investiga na stoa, à noite. O quadro é o leukoma, a tábua caiada em que Atenas publicava os avisos. Cada
// métrica fora da meta é um papiro nele: Sócrates examina com a lente de cristal, a
// câmera segue o barbante até o suspeito (o guardião), ele pergunta, o suspeito responde com a ação real e o selo de cera
// diz no que deu. A VERDADE se monta com as métricas ok; com todas, o caso fecha.

export type PropsSocrates = { g: Guardiao | null; quadro: Quadro };

// marcações de um caso, em quadros (30 por segundo). Pergunta e resposta têm tempo de leitura.
export const T = { ficha: 46, lupa0: 52, lupa1: 138, fio0: 142, fio1: 178, pergunta: 182, resposta: 286, carimbo: 396, parceiro: 408, recuo: 440, fim: 500 };

export const DESFECHO: Record<Desfecho, { cor: string; texto: string }> = {
  resolvido: { cor: "#16a34a", texto: "RESPONDIDA" },
  parceiro: { cor: "#dc2626", texto: "SEM SOLUÇÃO" },
  esteira: { cor: "#2563eb", texto: "NA ESTEIRA" },
  ajuste: { cor: "#d97706", texto: "EM AJUSTE" },
};

const GERAL = { x: 770, y: 165, z: 1 };
const FICHA = { w: 152, h: 52 };
const PALAVRA = "VERDADE";
const letra = (k: number): Pt => ({ x: 622 + k * 48, y: 44 + (k % 2) * 4 });
const posSuspeito = (k: number, n: number): Pt => ({ x: n <= 1 ? 780 : 396 + (k * 780) / (n - 1), y: 128 });
const posFicha = (k: number, n: number): Pt => {
  const linha1 = Math.ceil(n / 2), l = k < linha1 ? 0 : 1, i = l ? k - linha1 : k, na = l ? n - linha1 : linha1;
  return { x: 790 + (i - (na - 1) / 2) * 172 + (l ? 20 : -8), y: l ? 284 : 220 };
};
const giro = (k: number) => [-3, 2, -1.5, 3, -2.2][k % 5];

// ---------------------------------------------------------------- cenário
const GREGA = "M0,10 V0 H12 V7 H5 V4 M12,10 H17 V0";
/** Faixa de grega (meandro) de `n` voltas. */
const Grega: React.FC<{ x: number; y: number; n: number; cor: string; s?: number }> = ({ x, y, n, cor, s = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} fill="none" stroke={cor} strokeWidth={2}>{Array.from({ length: n }, (_, k) => <path key={k} d={GREGA} transform={`translate(${k * 17} 0)`} />)}</g>
);
const ColunaDorica: React.FC<{ x: number }> = ({ x }) => (
  <g transform={`translate(${x} 0)`} stroke={LINHA} strokeWidth={3.5}>
    <rect x={-26} y={20} width={52} height={330} fill="#d8c8a8" /><rect x={8} y={22} width={17} height={328} fill="#a8946e" stroke="none" />
    {[-15, -5, 5, 15].map((d) => <line key={d} x1={d} y1={26} x2={d} y2={350} stroke="#a8946e" strokeWidth={3} />)}
    <path d="M-27,22 L-40,4 H40 L27,22 Z" fill="#e9dcc0" /><rect x={-44} y={-10} width={88} height={15} fill="#efe4cc" />
  </g>
);
/** A stoa aberta para a noite: lua, Acrópole com fogueiras e um ramo de oliveira. */
const Parede: React.FC<{ f: number }> = React.memo(({ f }) => (
  <g>
    <defs><linearGradient id="soc-noite" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#141238" /><stop offset="0.7" stopColor="#3d2c6b" /><stop offset="1" stopColor="#9a4a5c" /></linearGradient></defs>
    <rect x={-200} y={-200} width={1700} height={800} fill="#8a4a32" />
    <rect x={-200} y={-60} width={500} height={420} fill="url(#soc-noite)" />
    {Array.from({ length: 22 }, (_, k) => <circle key={k} cx={-20 + ((k * 73) % 300)} cy={10 + ((k * 47) % 130)} r={k % 4 ? 1.2 : 2} fill="#fff" opacity={0.35 + 0.5 * Math.abs(Math.sin(f / 26 + k))} />)}
    <circle cx={70} cy={84} r={22} fill="#fef3c7" /><circle cx={62} cy={79} r={4} fill="#eadfae" /><circle cx={76} cy={92} r={5} fill="#eadfae" />
    <path d="M-60,250 L60,176 Q80,160 110,160 L236,160 Q262,166 300,214 L300,360 L-60,360 Z" fill="#231a45" />
    <g fill="#d9b98a" stroke="#231a45" strokeWidth={1}><polygon points="118,122 176,100 234,122" /><rect x={118} y={123} width={116} height={7} />{[0, 1, 2, 3, 4, 5, 6].map((k) => <rect key={k} x={122 + k * 16.4} y={131} width={9} height={24} />)}<rect x={113} y={155} width={126} height={6} /></g>
    {[104, 248].map((x, k) => <g key={x} transform={`translate(${x} ${k ? 170 : 160})`}><circle cy={-5} r={12 + Math.sin(f / 5 + k) * 2} fill="#fb923c" opacity={0.3} /><path d={`M-4,0 Q${Math.sin(f / 4 + k) * 4},-18 4,0 Z`} fill="#fbbf24" /></g>)}
    <path d="M-60,300 Q40,236 130,262 Q220,244 300,280 L300,360 L-60,360 Z" fill="#150f2e" />
    <g transform={`translate(276 56) rotate(${Math.sin(f / 34) * 2.5})`}><path d="M10,-14 Q-40,0 -82,34" stroke="#3b2a18" strokeWidth={5} fill="none" />
      {Array.from({ length: 11 }, (_, k) => <ellipse key={k} cx={2 - k * 8} cy={-10 + k * 4.4 + (k % 2 ? -9 : 9)} rx={11} ry={4} fill={k % 3 ? "#5b7f3a" : "#86a860"} stroke={LINHA} strokeWidth={1.5} transform={`rotate(${k % 2 ? 30 : -50} ${2 - k * 8} ${-10 + k * 4.4 + (k % 2 ? -9 : 9)})`} />)}</g>
    {/* parede pintada e uma ânfora: aparecem quando a câmera fecha */}
    <rect x={318} y={70} width={1000} height={12} fill="#e3b878" /><rect x={318} y={196} width={1000} height={5} fill="#e3b878" /><Grega x={326} y={88} n={60} cor="#e3b878" s={1.1} />
    <g transform="translate(374 318)" stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round">
      <path d="M-18,-158 q-30,2 -24,44 M18,-158 q30,2 24,44" fill="none" stroke={LINHA} strokeWidth={9} /><path d="M-18,-158 q-30,2 -24,44 M18,-158 q30,2 24,44" fill="none" stroke="#c2622d" strokeWidth={4} />
      <path d="M-15,-172 H15 L12,-138 Q50,-118 44,-72 Q38,-28 12,-10 L20,0 H-20 L-12,-10 Q-38,-28 -44,-72 Q-50,-118 -12,-138 Z" fill="#c2622d" />
      <path d="M-45,-104 Q0,-96 45,-104 L44,-62 Q0,-54 -44,-62 Z" fill="#1c120e" /><path d="M-19,-172 H19 V-164 H-19 Z" fill="#1c120e" />
      <path d="M-28,-64 l6,-16 l-8,-8 M-22,-80 l10,-4 M-22,-80 l8,16 M8,-62 l6,-16 l-8,-8 M14,-78 l10,-4 M14,-78 l8,16" fill="none" stroke="#f0a868" strokeWidth={3.5} strokeLinecap="round" /><circle cx={-20} cy={-89} r={4} fill="#f0a868" stroke="none" /><circle cx={16} cy={-87} r={4} fill="#f0a868" stroke="none" />
    </g>
    <ColunaDorica x={4} /><ColunaDorica x={288} />
    <rect x={-200} y={-200} width={1700} height={192} fill="#c9a46c" stroke={LINHA} strokeWidth={4} />
  </g>
));

/** Leukoma: a tábua caiada dos avisos públicos, com moldura pintada de grega. */
const Leukoma: React.FC = React.memo(() => (
  <g>
    <rect x={306} y={-2} width={960} height={324} fill="#000" opacity={0.35} transform="translate(6 8)" />
    <rect x={306} y={-2} width={960} height={324} fill="#a83e22" stroke={LINHA} strokeWidth={4} />
    <Grega x={326} y={-0.5} n={78} cor="#f6d9a4" s={0.7} /><Grega x={326} y={311.5} n={78} cor="#f6d9a4" s={0.7} />
    {[306, 1252].map((x) => <g key={x} transform={`translate(${x + 11} 14) rotate(90)`}><Grega x={0} y={0} n={24} cor="#f6d9a4" s={0.71} /></g>)}
    <rect x={320} y={11} width={932} height={298} fill="#e9dfc8" stroke={LINHA} strokeWidth={2.5} />
    {[86, 160, 236].map((y) => <path key={y} d={`M322,${y} H1250`} stroke="#d3c5a6" strokeWidth={2.5} />)}
    {Array.from({ length: 60 }, (_, k) => <path key={k} d={`M${328 + ((k * 97.3) % 900)},${18 + ((k * 53.7) % 284)} h${8 + (k % 5) * 7}`} stroke={k % 2 ? "#dacdb0" : "#f6efdd"} strokeWidth={2} strokeLinecap="round" />)}
    <path d="M1250,60 l-34,16 l-12,26 l-22,8 M322,250 l26,14 l8,24" stroke="#b8a884" strokeWidth={2} fill="none" />
    {/* óstracos: os cacos de cerâmica em que se votava e anotava */}
    <g transform="translate(356 24) rotate(-5)"><path d="M0,8 L34,-4 L88,2 L94,30 L60,44 L12,38 Z" fill="#c2622d" stroke={LINHA} strokeWidth={2} /><text x={46} y={18} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={700} fontSize={10} fill={LINHA}>CONHECE-TE</text><text x={48} y={31} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={700} fontSize={10} fill={LINHA}>A TI MESMO</text></g>
    <g transform="translate(524 20) rotate(6)"><path d="M4,0 L48,4 L58,26 L36,44 L0,34 Z" fill="#2b1a14" stroke={LINHA} strokeWidth={2} /><text x={28} y={19} textAnchor="middle" fontFamily="Georgia, serif" fontStyle="italic" fontSize={11} fill="#f0a868">só sei</text><text x={28} y={32} textAnchor="middle" fontFamily="Georgia, serif" fontStyle="italic" fontSize={11} fill="#f0a868">que…</text></g>
  </g>
));

/** VERDADE em blocos de mármore: cada letra se enche conforme as métricas ok (da primeira à última). */
const Verdade: React.FC<{ v: { ok: number; total: number } | null; f: number; brilho: number }> = ({ v, f, brilho }) => {
  const p = v ? (v.ok / v.total) * PALAVRA.length : 0;
  return (
    <g>
      {PALAVRA.split("").map((c, k) => {
        const q = letra(k), cheia = Math.min(1, Math.max(0, p - k)), inteira = cheia >= 1;
        const pulo = brilho > 0 ? -Math.abs(Math.sin(f / 5 + k * 0.7)) * 7 * brilho : 0;
        return (
          <g key={k} transform={`translate(${q.x} ${q.y + pulo}) rotate(${giro(k + 1) * 0.5})`}>
            {inteira ? <circle r={30} fill="#fde047" opacity={0.16 + 0.1 * Math.sin(f / 10 + k) + brilho * 0.25} /> : null}
            <polygon points="-20,-21 20,-21 20,20 -20,20" fill="#000" opacity={0.3} transform="translate(2 3)" />
            <polygon points="-20,-21 20,-21 20,20 -20,20" fill="#b9ad94" stroke={LINHA} strokeWidth={2} />
            <clipPath id={`soc-l${k}`}><rect x={-24} y={22 - 46 * cheia} width={48} height={46 * cheia} /></clipPath>
            <polygon points="-20,-21 20,-21 20,20 -20,20" fill={OURO} stroke={LINHA} strokeWidth={1.5} clipPath={`url(#soc-l${k})`} />
            <text y={11} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={900} fontSize={31} fill={inteira ? LINHA : cheia > 0 ? "#3b2f1c" : "#857a62"}>{c}</text>
            
          </g>
        );
      })}
      {v ? (
        <g transform="translate(1010 24) rotate(3)">
          <rect width={206} height={40} fill="#f2ddaa" stroke={LINHA} strokeWidth={1.5} />{[-5, 201].map((x) => <rect key={x} x={x} y={-3} width={10} height={46} rx={5} fill="#d9b873" stroke={LINHA} strokeWidth={1.8} />)}
          <text x={12} y={27} fontFamily={PX} fontSize={14} fill={v.ok === v.total ? SEV.ok : "#be123c"}>{`${v.ok}/${v.total}`}</text>
          <text x={122} y={17} fontFamily={SANS} fontSize={11} fontWeight={600} fill={LINHA}>métricas ok</text>
          <text x={122} y={31} fontFamily={SANS} fontSize={11} fill="#57534e">{v.ok === v.total ? "caso fechado" : `faltam ${v.total - v.ok}`}</text>
        </g>
      ) : null}
    </g>
  );
};

const Ficha: React.FC<{ c: Caso; n: number; carimbo: number }> = React.memo(({ c, n, carimbo }) => {
  const { w, h } = FICHA, linhas = quebra(c.kpi, 27, 2);
  return (
    <g>
      <rect x={-w / 2 + 2} y={-h / 2 + 4} width={w} height={h} fill="#000" opacity={0.3} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} fill="#f4e2b4" stroke={LINHA} strokeWidth={1.3} />
      {[-18, -9, 0, 9, 18].map((y) => <path key={y} d={`M${-w / 2 + 6},${y + 3} H${w / 2 - 5}`} stroke="#e6cd92" strokeWidth={1.2} />)}
      {/* varetas do rolo; a da esquerda tem a cor da gravidade */}
      {[-1, 1].map((d) => <rect key={d} x={(d * w) / 2 - 4} y={-h / 2 - 3} width={8} height={h + 6} rx={4} fill={d > 0 ? "#cfa860" : c.grave ? SEV.bad : SEV.warn} stroke={LINHA} strokeWidth={1.3} />)}
      {linhas.map((l, k) => <text key={k} x={-w / 2 + 11} y={-h / 2 + (linhas.length > 1 ? 12 : 16) + k * 10} fontFamily={SANS} fontSize={9} fontWeight={700} fill={LINHA}>{l}</text>)}
      <line x1={-w / 2 + 10} y1={1.5} x2={w / 2 - 8} y2={1.5} stroke="#b8924a" strokeWidth={0.8} />
      <text x={-w / 2 + 11} y={12} fontFamily={SANS} fontSize={8.5} fontWeight={800} fill={c.grave ? "#b91c1c" : "#b45309"}>{c.valor.length > 27 ? c.valor.slice(0, 26) + "…" : c.valor}</text>
      <text x={-w / 2 + 11} y={21.5} fontFamily={SANS} fontSize={7.5} fill="#57534e">{`meta: ${c.meta.length > 28 ? c.meta.slice(0, 27) + "…" : c.meta}`}</text>
      <text x={w / 2 - 6} y={-h / 2 + 10} textAnchor="end" fontFamily={PX} fontSize={5.5} fill="#8a6a30">{`#${n}`}</text>
      {carimbo >= 0 ? <Selo texto={DESFECHO[c.desfecho].texto} cor={DESFECHO[c.desfecho].cor} t={carimbo} x={40} y={14} tam={5.4} giro={-8} /> : null}
    </g>
  );
});

type Cara = "calmo" | "suando" | "aliviado";
/** Medalhão de cerâmica com o retrato do guardião. */
const Retrato: React.FC<{ s: Suspeito; f: number; cara: Cara }> = React.memo(({ s, f, cara }) => {
  const v = VISUAL[s.id], id = "soc-r-" + s.id.replace(/\W/g, "");
  const treme = cara === "suando" ? Math.sin(f * 1.7) * 0.9 : 0;
  return (
    <g>
      <circle cx={2} cy={0} r={48} fill="#000" opacity={0.3} />
      <circle cy={-4} r={47} fill="#1c120e" stroke={LINHA} strokeWidth={2} />
      <circle cy={-4} r={43} fill="none" stroke="#d9733a" strokeWidth={2.6} strokeDasharray="5 3.2" />
      <clipPath id={id}><circle cy={-4} r={38.5} /></clipPath>
      <circle cy={-4} r={39} fill={cara === "aliviado" ? "#a3b86c" : cara === "suando" ? "#e0552f" : "#d9833f"} stroke={LINHA} strokeWidth={1.5} />
      <g clipPath={`url(#${id})`}>
        <g transform={`translate(${treme} 0)`}>
          {s.id === "cerbero"
            ? <g transform="translate(0 64) scale(0.5)"><Cerbero pose={cara === "suando" ? "susto" : cara === "aliviado" ? "feliz" : "normal"} f={f} tp={cara === "suando" ? f % 18 : 99} placa={{ cor: "#94a3b8", texto: "", esc: 0.0001, bal: 0 }} /></g>
            : v ? <g transform="translate(0 92) scale(0.56)"><Deus f={f} pose={cara === "aliviado" ? "festa" : "parado"} atributo="nenhum" toga={v.toga} cabelo={v.cabelo} barba={v.barba} coroa={v.coroa} cemOlhos={v.cemOlhos} olhos={cara === "suando" ? "susto" : "abertos"} /></g>
            : <text y={10} textAnchor="middle" fontSize={40}>{s.icone}</text>}
        </g>
        {cara === "suando" ? [0, 1, 2].map((k) => { const t = ((f + k * 11) % 33) / 33; return <path key={k} d="M0,-5 q4,6 0,9 q-4,-3 0,-9 Z" fill="#7dd3fc" stroke={LINHA} strokeWidth={0.8} transform={`translate(${[-20, 21, 17][k]} ${-24 + t * 34})`} opacity={1 - t} />; }) : null}
      </g>
      <path d="M-42,31 H42 L46,40 L42,50 H-42 L-46,40 Z" fill="#f2ddaa" stroke={LINHA} strokeWidth={1.6} />
      <text y={44.5} textAnchor="middle" fontFamily={SANS} fontSize={s.nome.length > 11 ? 9.5 : 11.5} fontWeight={700} fill={LINHA}>{s.nome}</text>
    </g>
  );
});

/** Caco de cerâmica com a silhueta do parceiro N2, presa ao lado do suspeito. */
const Parceiro: React.FC<{ nome: string; k: number; f: number }> = ({ nome, k, f }) => (
  <g transform={`rotate(7) scale(${entre(1, 1.12, k)}) translate(${k > 0.5 ? Math.sin(f / 2) * 0.8 : 0} 0)`}>
    <path d="M-20,-22 L8,-27 L23,-14 L21,27 L-18,26 L-24,4 Z" fill="#f2ddaa" stroke={LINHA} strokeWidth={1.4} />
    <path d="M-17,-18 L7,-22 L18,-11 L18,12 H-18 Z" fill={k > 0.5 ? "#e0552f" : "#c2622d"} />
    <path d="M-12,12 Q-12,-1 0,-1 Q12,-1 12,12 Z" fill="#0f172a" /><circle cy={-8} r={7} fill="#0f172a" />
    <text y={-4} textAnchor="middle" fontFamily={PX} fontSize={8} fill="#fde68a">2</text>
    <text y={21} textAnchor="middle" fontFamily={SANS} fontSize={7.5} fontWeight={700} fill={LINHA}>{nome}</text>
  </g>
);

// ---------------------------------------------------------------- a atuação do detetive em cada momento do caso
const fala = (f: number) => 0.25 + 0.75 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1));
const pt = (a: Pt, b: Pt, k: number): Pt => ({ x: entre(a.x, b.x, k), y: entre(a.y, b.y, k) });
const DESCANSO: Pt = { x: 62, y: -92 }, OLHO: Pt = { x: 46, y: -166 }, QUEIXO: Pt = { x: 22, y: -146 }, MESA: Pt = { x: -58, y: -78 };

function atuar(t: number, f: number, c: Caso | null): Atuacao {
  const base: Atuacao = { mao: DESCANSO, maoE: MESA, objeto: "nenhum", testa: 0, boca: 0, olhar: { x: 1, y: -0.2 }, inclina: 0 };
  if (!c) {                                             // entre um caso e outro: pensa na verdade que falta
    const gole = Math.sin(Math.PI * fase(t, 90, 170));
    return { ...base, objeto: "taca", mao: pt({ x: 60, y: -100 }, { x: 34, y: -168 }, suave(gole)), testa: 0.4, olhar: { x: 1, y: -1 }, maoE: MESA };
  }
  if (t < T.lupa0) {                                    // larga a taça e vai atrás da pista
    const k = suave(fase(t, 8, T.lupa0));
    return { ...base, objeto: t < 18 ? "nenhum" : "lente", mao: pt(DESCANSO, OLHO, k), testa: 0.5 * k, inclina: k * 4 };
  }
  if (t < T.fio0) return { ...base, objeto: "lente", mao: { x: OLHO.x + Math.sin(f / 11) * 3, y: OLHO.y + Math.cos(f / 15) * 2 }, testa: 0.7, inclina: 5 + Math.sin(f / 20), olhar: { x: entre(-0.5, 1.3, fase((t - T.lupa0) % 44, 0, 40)), y: 0 } };
  if (t < T.pergunta) {                                 // puxa o fio: solta o braço para o lado do quadro
    const k = freia(fase(t, T.fio0, T.fio0 + 16));
    return { ...base, objeto: "fio", mao: pt(OLHO, { x: 124, y: -176 }, k), testa: -0.6, inclina: 5 + k * 5, olhar: { x: 1.3, y: -0.2 } };
  }
  if (t < T.resposta) {                                 // bate na mesa, aponta e pergunta
    const d = t - T.pergunta;
    if (d < 9) return { ...base, mao: pt({ x: 100, y: -214 }, { x: 70, y: -62 }, fase(d, 3, 7)), testa: -1, boca: 0.9, inclina: 6 + d * 0.5 };
    const k = suave(fase(d, 12, 24)), bate = Math.max(0, Math.sin(f / 6)) * 7, calou = d > 84;
    return { ...base, mao: pt({ x: 70, y: -62 }, { x: 118 + bate, y: -172 - bate * 0.5 }, k), aponta: k > 0.5, testa: -1, boca: calou ? 0 : fala(f), inclina: 10 - k * 2, olhar: { x: 1.3, y: 0 } };
  }
  if (t < T.carimbo - 14) {                             // ouve com a mão na barba, desconfiado
    const k = suave(fase(t, T.resposta, T.resposta + 18));
    return { ...base, mao: pt({ x: 118, y: -172 }, { x: QUEIXO.x, y: QUEIXO.y + Math.sin(f / 9) * 5 }, k), testa: 0.2 + 0.5 * Math.sin(f / 26), inclina: 8 - k * 7, olhar: { x: 1.1, y: 0.1 } };
  }
  if (t < T.recuo) {                                    // levanta o sinete e sela
    const sobe = suave(fase(t, T.carimbo - 14, T.carimbo)), desce = fase(t, T.carimbo, T.carimbo + 5);
    return { ...base, objeto: "sinete", mao: pt(pt(QUEIXO, { x: 86, y: -226 }, sobe), { x: 96, y: -74 }, desce), testa: c.desfecho === "resolvido" ? 0.6 : -0.7, inclina: desce * 8, boca: desce > 0 && t < T.carimbo + 14 ? 0.6 : 0 };
  }
  const k = Math.sin(Math.PI * fase(t, T.recuo, T.fim));
  return c.desfecho === "resolvido"                     // respondeu: dedo para o alto. Não respondeu: coça a careca
    ? { ...base, mao: pt({ x: 96, y: -74 }, { x: 66, y: -246 }, Math.min(1, k * 1.5)), aponta: k > 0.5, feliz: true, inclina: k * 4 }
    : { ...base, mao: pt({ x: 96, y: -74 }, { x: 40 + Math.sin(f / 3) * 4, y: -214 }, Math.min(1, k * 1.5)), testa: -0.5, inclina: -3 * k };
}

// ---------------------------------------------------------------- primeiro plano: a mesa
const Mesa: React.FC<{ f: number }> = ({ f }) => (
  <g>
    <rect x={-20} y={306} width={300} height={20} fill="#b9a27a" stroke={LINHA} strokeWidth={4} />
    <rect x={-20} y={298} width={312} height={15} rx={3} fill="#efe4cc" stroke={LINHA} strokeWidth={4} />
    {/* rolos de papiro */}
    {[[20, 290], [44, 290], [32, 276]].map(([x, y], k) => <g key={k}><rect x={x - 22} y={y - 8} width={60} height={15} rx={7} fill={["#e9cf94", "#f4e2b4", "#dcbc78"][k]} stroke={LINHA} strokeWidth={2.5} /><circle cx={x + 32} cy={y} r={4} fill="none" stroke="#8a6a30" strokeWidth={2} /></g>)}
    <rect x={40} y={267} width={6} height={17} fill="#b3243f" stroke={LINHA} strokeWidth={1.5} />
    {/* a coruja de Atena: quieta, só vira a cabeça e pisca */}
    <g transform="translate(252 298)" stroke={LINHA} strokeWidth={3} strokeLinejoin="round">
      <path d="M-17,-2 C-23,-34 -14,-46 0,-46 C14,-46 23,-34 17,-2 Z" fill="#8b6b4a" /><path d="M-9,-4 C-12,-22 12,-22 9,-4 Z" fill="#e9d3a8" strokeWidth={2} />
      <g transform={`translate(${Math.sin(f / 40) > 0.3 ? 2 : -2} -38)`}><path d="M-17,10 C-22,-10 -15,-16 -17,-24 L-7,-16 H7 L17,-24 C15,-16 22,-10 17,10 Z" fill="#8b6b4a" />
        {[-7.5, 7.5].map((x) => <g key={x}><circle cx={x} cy={-3} r={7} fill="#fde68a" strokeWidth={2} />{f % 97 < 5 ? <path d={`M${x - 6},-3 h12`} /> : <circle cx={x + (Math.sin(f / 40) > 0.3 ? 2 : -2)} cy={-3} r={2.6} fill={LINHA} stroke="none" />}</g>)}
        <polygon points="-3,2 3,2 0,8" fill="#f59e0b" strokeWidth={1.8} /></g>
      <path d="M-8,0 v3 M-3,0 v3 M4,0 v3 M9,0 v3" stroke="#f59e0b" />
    </g>
  </g>
);

const semente = (k: number) => { const s = Math.sin(k * 91.7) * 43758.5; return s - Math.floor(s); };

// ---------------------------------------------------------------- a cena
export const CenaSocrates: React.FC<PropsSocrates> = ({ g, quadro: novo }) => {
  const f = useCurrentFrame();
  const v = verdadeDe(g);
  const paz = v !== null && v.ok === v.total;
  const dorme = g !== null && (g.pausado || !g.ativo);

  // o quadro só troca na virada de um caso: dado novo no meio da conversa não muda o rosto do suspeito
  const volta = Math.floor(f / T.fim), t = f % T.fim;
  const preso = useRef<{ volta: number; quadro: Quadro }>({ volta: -1, quadro: novo });
  if (preso.current.volta !== volta || preso.current.quadro.casos.length === 0) preso.current = { volta, quadro: novo };
  const { casos, suspeitos } = preso.current.quadro;
  const n = casos.length, parado = paz || dorme || n === 0;
  const i = parado ? -1 : (volta % (n + 1)) - 1;        // a cada rodada, uma passada pela palavra VERDADE
  const c = i >= 0 ? casos[i] : null;

  const pf = casos.map((_, k) => posFicha(k, n));
  const alfF = (k: number): Pt => ({ x: pf[k].x + 22, y: pf[k].y - FICHA.h / 2 - 0.5 });
  const iSus = (caso: Caso) => suspeitos.findIndex((s) => s.id === caso.suspeito);
  const pSus = suspeitos.map((_, k) => posSuspeito(k, suspeitos.length));
  const alfS = (k: number): Pt => ({ x: pSus[k].x, y: pSus[k].y + 49 });   // pé do medalhão: o fio não cruza o rosto
  const pPar = (k: number): Pt => ({ x: pSus[k].x + (k === suspeitos.length - 1 && k > 0 ? -66 : 68), y: pSus[k].y + 20 });

  // câmera: geral, entra na ficha, segue o barbante até o suspeito, aproxima devagar, (vai ao parceiro) e recua
  const s = c ? iSus(c) : -1;
  const foiAoParceiro = !!c && c.desfecho === "parceiro" && !!suspeitos[s]?.parceiro;
  let tomadas: Tomada[];
  if (c) {
    const F = { x: pf[i].x, y: pf[i].y, z: 2.9 }, S = { x: pSus[s].x, y: pSus[s].y + 2 };
    tomadas = [{ t: 0, ...GERAL }, { t: 14, ...GERAL }, { t: T.ficha, ...F }, { t: T.fio0, ...F, z: 3.05 }, { t: T.fio1, ...S, z: 2.6 }, { t: T.carimbo + 8, ...S, z: 2.95 },
      ...(foiAoParceiro ? [{ t: T.parceiro + 16, x: (S.x + pPar(s).x) / 2, y: S.y + 8, z: 2.7 }, { t: T.recuo + 4, x: (S.x + pPar(s).x) / 2, y: S.y + 8, z: 2.7 }] : [{ t: T.recuo - 10, ...S, z: 2.95 }]),
      { t: T.fim - 22, ...GERAL }, { t: T.fim, ...GERAL }];
  } else if (parado) tomadas = [{ t: 0, ...GERAL }];
  else tomadas = [{ t: 0, ...GERAL }, { t: 60, x: 800, y: 66, z: 1.75 }, { t: T.fim - 70, x: 840, y: 66, z: 1.85 }, { t: T.fim - 10, ...GERAL }];
  const cam = camera(t, tomadas);
  const tr1 = c ? tremor(t, T.pergunta + 7, 6) : { x: 0, y: 0 }, tr2 = c ? tremor(t, T.carimbo + 5, 8) : { x: 0, y: 0 };
  const perto = fase(cam.z, 1, 2.4);

  const interroga = c !== null && t >= T.fio1 - 6 && t < T.recuo;
  const alvoTela = c ? naTela(cam, t < T.fio0 ? pf[i] : pSus[s]) : { x: 770, y: 150 };
  const foco = c ? { x: entre(alvoTela.x, 770, 0.3), y: alvoTela.y } : { x: 770, y: 120 };

  // o moscardo: ronda o chapéu; na hora da pergunta, voa para cima do suspeito
  const mosca = (q: number): Pt => {
    const tq = t - (f - q), vai = c ? suave(fase(tq, T.pergunta + 6, T.pergunta + 34)) * (1 - suave(fase(tq, T.carimbo, T.carimbo + 30))) : 0;
    const casa = { x: 150 + Math.sin(q / 13) * 78, y: 62 + Math.sin(q / 7.5) * 20 };
    const cima = { x: alvoTela.x + Math.sin(q / 8) * 118, y: alvoTela.y - 40 + Math.cos(q / 5.5) * 46 };
    return pt(casa, cima, vai);
  };

  // legenda
  let quem = "SÓCRATES", cor = "#be123c", texto = "", tl = t;
  if (dorme) texto = "O filósofo está de folga. Use Retomar na aba para reabrir os casos.";
  else if (paz) { cor = "#15803d"; texto = `Todas as ${v!.total} perguntas foram respondidas. A verdade apareceu inteira. Caso encerrado.`; tl = 400; }
  else if (n === 0) texto = "Procurando pistas. Os interrogatórios ainda não chegaram.";
  else if (!c) texto = v ? `${v.ok} de ${v.total} perguntas têm resposta. Faltam ${v.total - v.ok} para a verdade aparecer inteira.` : "Só sei que nada sei. Vamos às perguntas.";
  else if (t < T.pergunta) { quem = `CASO ${i + 1} DE ${n}`; cor = c.grave ? "#b91c1c" : "#b45309"; texto = `${c.kpi}. Hoje: ${c.valor || "sem valor"}. Meta: ${c.meta || "sem meta"}.`; }
  else if (t < T.resposta) { texto = c.pergunta; tl = t - T.pergunta; }
  else if (t < T.parceiro || !foiAoParceiro) { quem = suspeitos[s].nome.toUpperCase(); cor = VISUAL[c.suspeito]?.toga ?? "#475569"; texto = c.resposta; tl = t - T.resposta; }
  else { texto = `${suspeitos[s].nome} não resolveu. Agora quem responde é ${c.parceiro || suspeitos[s].parceiro}.`; tl = t - T.parceiro; }

  const atuacao: Atuacao = dorme
    ? { mao: DESCANSO, maoE: MESA, objeto: "nenhum", testa: 0, boca: 0, olhar: { x: 0, y: 0 }, inclina: -4, dorme: true }
    : paz ? { mao: { x: 70 + Math.sin(f / 8) * 8, y: -246 }, maoE: MESA, objeto: "nenhum", testa: 0.5, boca: 0, olhar: { x: 1, y: -0.5 }, inclina: 3, feliz: true }
    : atuar(t, f, c);

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <g transform={`translate(${tr1.x + tr2.x} ${tr1.y + tr2.y})`}>
        <g transform={enquadra(cam, 0.28)}><Parede f={f} /></g>

        <g transform={enquadra(cam)}>
          <Leukoma />
          <Verdade v={v} f={f} brilho={paz ? 1 : c?.desfecho === "resolvido" ? fase(t, T.recuo + 26, T.recuo + 34) * (1 - fase(t, T.fim - 10, T.fim)) : 0} />

          {/* barbantes: suspeito-parceiro e suspeito-ficha; o do caso aberto se estica na hora */}
          {suspeitos.map((q, k) => q.parceiro ? <Barbante key={q.id} a={alfS(k)} b={{ x: pPar(k).x, y: pPar(k).y + 24 }} cor="#991b1b" larg={1.6} op={k === s && foiAoParceiro && t > T.parceiro ? 0.25 : 0.6} f={f} /> : null)}
          {casos.map((q, k) => {
            const j = iSus(q); if (j < 0) return null;
            const aberto = k === i, d = DESFECHO[paz ? "resolvido" : q.desfecho].cor;
            return <Barbante key={q.id} a={alfF(k)} b={alfS(j)} f={f} larg={aberto ? 2.6 : 1.7} op={aberto ? 1 : entre(0.75, 0.28, perto)}
              cor={aberto && t < T.carimbo + 5 ? "#f43f5e" : d} k={aberto ? suave(fase(t, T.fio0, T.fio1)) : 1} />;
          })}
          {/* respondida: o fio verde corre da ficha até a VERDADE */}
          {c?.desfecho === "resolvido" && t > T.recuo ? <Barbante a={alfF(i)} b={{ x: letra(i % 7).x, y: letra(i % 7).y + 20 }} cor="#22c55e" larg={3} k={suave(fase(t, T.recuo, T.recuo + 28))} f={f} /> : null}
          {paz ? suspeitos.map((q, k) => <Barbante key={"p" + q.id} a={alfS(k)} b={{ x: letra(k).x, y: letra(k).y + 20 }} cor={OURO} larg={2.6} f={f} />) : null}

          {casos.map((q, k) => {
            const aberto = k === i;
            const solta = aberto ? Math.sin(Math.PI * fase(t, 10, T.ficha)) : 0;
            return (
              <g key={q.id} transform={`translate(${pf[k].x} ${pf[k].y - solta * 7}) rotate(${giro(k) * (aberto ? 1 - fase(t, 10, T.ficha) * 0.8 : 1)}) scale(${1 + solta * 0.14})`}>
                <Ficha c={paz ? { ...q, desfecho: "resolvido" } : q} n={k + 1} carimbo={aberto ? (t >= T.recuo - 4 ? 99 : -1) : 99} />
              </g>
            );
          })}
          {suspeitos.map((q, k) => {
            const alvo = k === s && c !== null && t >= T.fio1 - 6 && t < T.fim - 24;
            const cara: Cara = paz ? "aliviado" : !alvo ? "calmo" : t < T.carimbo + 5 ? "suando" : c!.desfecho === "resolvido" ? "aliviado" : "suando";
            const pulo = alvo ? Math.sin(Math.PI * fase(t, T.pergunta + 6, T.pergunta + 18)) : 0;
            return (
              <g key={q.id}>
                {q.parceiro ? <g transform={`translate(${pPar(k).x} ${pPar(k).y})`}><Parceiro nome={q.parceiro} f={f} k={k === s && foiAoParceiro ? fase(t, T.parceiro + 12, T.parceiro + 20) : 0} /></g> : null}
                <g transform={`translate(${pSus[k].x} ${pSus[k].y - pulo * 6}) rotate(${giro(k + 2) * (1 + pulo)}) scale(${1 + pulo * 0.07})`}>
                  <Retrato s={q} cara={cara} f={alvo || paz ? f : 20 + k * 7} />
                  {alvo ? <Selo texto={DESFECHO[c!.desfecho].texto} cor={DESFECHO[c!.desfecho].cor} t={t - T.carimbo} x={0} y={14} tam={8} /> : null}
                </g>
              </g>
            );
          })}
          {s >= 0 && foiAoParceiro && t > T.parceiro ? <Barbante a={alfS(s)} b={{ x: pPar(s).x, y: pPar(s).y + 24 }} cor="#ef4444" larg={3} k={suave(fase(t, T.parceiro, T.parceiro + 16))} f={f} /> : null}
          {casos.map((q, k) => <Alfinete key={q.id} p={alfF(k)} cor={k === i && t < T.recuo ? "#e11d48" : DESFECHO[paz ? "resolvido" : q.desfecho].cor} r={3.4} />)}
          {suspeitos.map((q, k) => <g key={q.id}><Alfinete p={alfS(k)} r={3.6} /><Alfinete p={{ x: pSus[k].x, y: pSus[k].y - 45 }} r={3.6} /></g>)}

          {/* a lupa passeia pela ficha e aumenta de verdade o que está embaixo */}
          {c && t >= T.ficha - 6 && t < T.fio0 + 8 ? (() => {
            const ida = fase(t, T.lupa0, T.lupa1), sob = entre(60, 0, estala(fase(t, T.ficha - 6, T.lupa0 + 4))) + suave(fase(t, T.fio0, T.fio0 + 8)) * 70;
            const L = { x: pf[i].x - 60 + (ida < 0.5 ? suave(ida * 2) : suave((ida - 0.5) * 2)) * 74, y: pf[i].y + (ida < 0.5 ? -13 : 12) + sob };
            const r = 19, m = 1.55;
            return (
              <g>
                <clipPath id="soc-lupa"><circle cx={L.x} cy={L.y} r={r} /></clipPath>
                <line x1={L.x + r * 0.75} y1={L.y + r * 0.75} x2={L.x + r * 1.75} y2={L.y + r * 1.75} stroke={LINHA} strokeWidth={7} strokeLinecap="round" />
                <line x1={L.x + r * 0.75} y1={L.y + r * 0.75} x2={L.x + r * 1.75} y2={L.y + r * 1.75} stroke="#92400e" strokeWidth={4.4} strokeLinecap="round" />
                <g clipPath="url(#soc-lupa)">
                  <rect x={L.x - r} y={L.y - r} width={r * 2} height={r * 2} fill="#efe7d3" />
                  <g transform={`translate(${L.x} ${L.y}) scale(${m}) translate(${pf[i].x - L.x} ${pf[i].y - L.y})`}><Ficha c={c} n={i + 1} carimbo={-1} /></g>
                  <circle cx={L.x} cy={L.y} r={r} fill="#bae6fd" opacity={0.12} />
                </g>
                <circle cx={L.x} cy={L.y} r={r} fill="none" stroke={LINHA} strokeWidth={4.6} />
                <circle cx={L.x} cy={L.y} r={r} fill="none" stroke={OURO} strokeWidth={2.6} />
                <path d={`M${L.x - r * 0.7},${L.y - r * 0.35} A${r * 0.8} ${r * 0.8} 0 0 1 ${L.x - r * 0.1},${L.y - r * 0.76}`} stroke="#fff" strokeWidth={2} fill="none" strokeLinecap="round" opacity={0.9} />
              </g>
            );
          })() : null}
        </g>

        <Foco id="soc-foco" p={foco} raio={entre(900, 470, perto)} forca={paz ? 0 : interroga ? 1 : perto * 0.6} />
        {/* a lamparina de bronze desce e balança em cima do suspeito */}
        {interroga ? (() => {
          const k = freia(fase(t, T.fio1 - 6, T.fio1 + 10)) * (1 - suave(fase(t, T.recuo - 14, T.recuo)));
          return (
            <g transform={`translate(${alvoTela.x} ${-70 + k * 94}) rotate(${Math.sin(t / 13) * 9 * Math.exp(-(t - T.fio1) / 120)} 0 -60)`} opacity={k}>
              <polygon points="-30,18 30,18 190,340 -190,340" fill="#fbbf24" opacity={0.13} />
              <path d="M0,-120 V-34 M0,-34 L-34,2 M0,-34 L34,2" stroke={LINHA} strokeWidth={4} fill="none" /><path d="M0,-120 V-34" stroke="#b8863b" strokeWidth={1.6} strokeDasharray="5 3" />
              {[-1, 1].map((d) => <g key={d} transform={`translate(${d * 43} 0)`}><circle cy={-8} r={17 + Math.sin(f / 4 + d) * 2} fill="#fbbf24" opacity={0.3} /><path d={`M-6,2 Q${-5 + Math.sin(f / 4 + d) * 4},-12 ${Math.sin(f / 3 + d) * 3},-23 Q7,-10 6,2 Z`} fill="#f97316" /><path d="M-3,2 Q0,-12 3,2 Z" fill="#fef9c3" /></g>)}
              <path d="M-50,2 Q-36,6 -26,2 H26 Q36,6 50,2 Q40,24 0,24 Q-40,24 -50,2 Z" fill="#b8863b" stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" /><path d="M-30,11 H30" stroke="#f6d9a4" strokeWidth={2.5} strokeDasharray="5 4" />
            </g>
          );
        })() : null}
        {/* poeira na luz */}
        {Array.from({ length: 14 }, (_, k) => <circle key={k} cx={(semente(k) * 1280 + f * (0.15 + semente(k + 9) * 0.3)) % 1280} cy={40 + semente(k + 30) * 250 + Math.sin(f / 40 + k) * 12} r={1 + semente(k + 50) * 1.3} fill="#fde68a" opacity={0.28} />)}

        {/* primeiro plano: Sócrates e a mesa; chega mais perto quando a câmera fecha */}
        <g transform={`translate(${-perto * 14} ${perto * 14}) scale(${1 + perto * 0.06})`}>
          <g transform="translate(140 392) scale(1.24)"><Detetive f={f} a={atuacao} /></g>
          <Mesa f={f} />
        </g>
        {/* o fio na mão dele, esticado até o quadro */}
        {c && t >= T.fio0 + 4 && t < T.pergunta ? <Barbante a={{ x: 332, y: 226 }} b={alvoTela} cor="#f43f5e" larg={3.4} f={f * 3} op={1 - fase(t, T.fio1 - 4, T.pergunta)} /> : null}
        {dorme ? null : <Moscardo f={f} p={mosca(f)} rastro={[2, 4, 6, 8, 10].map((k) => mosca(f - k))} s={1.15} />}
        {c && t >= T.pergunta + 7 && t < T.pergunta + 18 ? Array.from({ length: 7 }, (_, k) => { const a = Math.PI * (1.05 + k * 0.15), d = freia(fase(t, T.pergunta + 7, T.pergunta + 18)); return <line key={k} x1={226 + Math.cos(a) * (20 + d * 24)} y1={300 + Math.sin(a) * (14 + d * 20)} x2={226 + Math.cos(a) * (36 + d * 34)} y2={300 + Math.sin(a) * (26 + d * 30)} stroke="#fff7e0" strokeWidth={4} strokeLinecap="round" opacity={1 - d} />; }) : null}
        {paz ? Array.from({ length: 40 }, (_, k) => <rect key={k} x={semente(k) * 1280} y={((semente(k + 70) * 420 + f * (1.4 + semente(k + 5))) % 420) - 20} width={11} height={5} rx={2.5} fill={["#65a30d", "#facc15", "#3f6212", "#fde68a"][k % 4]} transform={`rotate(${f * 4 + k * 40} ${semente(k) * 1280 + 4} ${((semente(k + 70) * 420 + f * (1.4 + semente(k + 5))) % 420) - 17})`} />) : null}
        {paz ? <Selo texto="CASO ENCERRADO" cor="#15803d" t={60} x={790} y={206} tam={30} giro={-6} /> : null}
      </g>

      <Legenda quem={quem} cor={cor} texto={texto} t={tl} />
      {/* placa da porta e as metas dele (uma luz por SLO) */}
      <g transform="translate(14 12)">
        <rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} />
        <text x={12} y={17} {...fonteDe("SÓCRATES", 11)} fill={LINHA}>SÓCRATES</text>
        <text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{g?.nota === null || !g ? "investigador da verdade" : `investigador · nota ${Math.round(g.nota!)}%`}</text>
        {(g?.slos ?? []).slice(0, 5).map((q, k) => <circle key={q.id} cx={163 + k * 10.5} cy={25} r={4.2} fill={SEV[q.sev]} stroke={LINHA} strokeWidth={2} opacity={q.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />)}
      </g>
    </svg>
  );
};
